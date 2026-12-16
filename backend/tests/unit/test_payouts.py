"""Unit and adapter tests for BE-09: payout_calc, ExecutePayout (AT-07/08), and bKash."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import httpx
import pytest

from phero.application.ports.dropoffs import DropoffRecord
from phero.application.ports.payout import PayoutProvider, PayoutRequest
from phero.application.use_cases.payouts import ExecutePayout
from phero.domain.errors import ConflictError
from phero.domain.services.payout_calc import (
    calculate_collector_payout,
    calculate_shop_commission,
)
from phero.domain.values import (
    DropoffStatus,
    Kg,
    LedgerEventType,
    OutboxTopic,
    PayoutProviderKind,
    PayoutStatus,
    Phone,
    RewardType,
    Taka,
)
from phero.infrastructure.payout import (
    BkashSandboxPayoutProvider,
    CompositePayoutProvider,
    SimulatedPayoutProvider,
    VoucherPayoutProvider,
)
from tests.fakes.auth import DEMO_SHOP_ID
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.network import DEMO_COLLECTOR_ID, FakeCollectorRepository
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.payout import FakePayoutProvider, FakePayoutRepository
from tests.fakes.uow import FakeUnitOfWork


def test_payout_calc_rounds_half_up_to_whole_taka_and_exact_commission() -> None:
    # BR-01: 2.8 kg x Tk 12 = 33.6 -> Tk 34.00 (matches mockup).
    assert calculate_collector_payout(Kg(Decimal("2.800")), tk_per_kg=Decimal("12")) == Taka(
        Decimal("34.00")
    )
    # Half-up boundary: 1.5 x 1 = 1.5 -> 2.00; 1.49 x 1 = 1.49 -> 1.00.
    assert calculate_collector_payout(Kg(Decimal("1.500")), tk_per_kg=Decimal("1")) == Taka(
        Decimal("2.00")
    )
    assert calculate_collector_payout(Kg(Decimal("1.490")), tk_per_kg=Decimal("1")) == Taka(
        Decimal("1.00")
    )
    # BR-02: 2.8 kg x Tk 3 = Tk 8.40.
    assert calculate_shop_commission(Kg(Decimal("2.800")), commission_per_kg=Decimal("3")) == Taka(
        Decimal("8.40")
    )


def _make_harness(
    provider: PayoutProvider,
) -> tuple[
    ExecutePayout,
    FakeDropoffRepository,
    FakeLedgerRepository,
    FakeOutboxRepository,
    FakePayoutRepository,
]:
    dropoffs = FakeDropoffRepository()
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    payouts = FakePayoutRepository()
    collectors = FakeCollectorRepository.with_demo_collector()

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox, payouts=payouts)

    uc = ExecutePayout(
        uow_factory=_uow_factory,
        collector_repo=collectors,
        payout_provider=provider,
        payout_tk_per_kg=Decimal("12"),
        commission_tk_per_kg=Decimal("3"),
        retry_backoff_base_s=0,
    )
    return uc, dropoffs, ledger, outbox, payouts


async def _add_dropoff(
    dropoffs: FakeDropoffRepository,
    *,
    status: DropoffStatus = DropoffStatus.APPROVED,
    reward: RewardType = RewardType.BKASH,
    kg: Decimal = Decimal("2.800"),
) -> UUID:
    d_id = uuid4()
    await dropoffs.add(
        DropoffRecord(
            id=d_id,
            code=f"D-{d_id.hex[:4].upper()}",
            shop_id=DEMO_SHOP_ID,
            collector_id=DEMO_COLLECTOR_ID,
            typed_kg=Kg(kg),
            all_items_on_mat=False,
            reward=reward,
            status=status,
            idempotency_key=f"idem:{d_id}",
            received_at=datetime.now(UTC),
            decided_at=datetime.now(UTC),
        )
    )
    return d_id


async def test_execute_payout_refuses_non_approved_dropoffs_br11() -> None:
    provider = FakePayoutProvider()
    uc, dropoffs, _ledger, _outbox, _payouts = _make_harness(provider)

    for bad_status in (DropoffStatus.HELD, DropoffStatus.BLOCKED, DropoffStatus.REJECTED):
        d_id = await _add_dropoff(dropoffs, status=bad_status)
        with pytest.raises(ConflictError) as exc_info:
            await uc.execute(d_id)
        assert exc_info.value.code == "DROPOFF_NOT_PAYABLE"
    assert provider.paid_count == 0


async def test_execute_payout_is_idempotent_at07() -> None:
    provider = FakePayoutProvider()
    uc, dropoffs, ledger, outbox, _payouts = _make_harness(provider)
    d_id = await _add_dropoff(dropoffs)

    first = await uc.execute(d_id)
    second = await uc.execute(d_id)

    assert first.status == PayoutStatus.SENT
    assert first.amount_bdt == Taka(Decimal("34.00"))
    assert second == first
    assert provider.paid_count == 1
    assert len(provider.calls) == 1

    saved_dropoff = await dropoffs.get(d_id)
    assert saved_dropoff is not None
    assert saved_dropoff.status == DropoffStatus.PAID
    assert saved_dropoff.payout_bdt == Taka(Decimal("34.00"))
    assert saved_dropoff.commission_bdt == Taka(Decimal("8.40"))

    entries = await ledger.list_entries()
    assert len(entries) == 1
    assert entries[0].event_type == LedgerEventType.PAYOUT_SENT
    assert (await ledger.verify()).ok is True

    outbox_msgs = await outbox.claim_batch(limit=10)
    assert len(outbox_msgs) == 1
    assert outbox_msgs[0].topic == OutboxTopic.SMS_SEND


async def test_execute_payout_retries_twice_then_succeeds_once_at08() -> None:
    provider = FakePayoutProvider(fail_next_n=2)
    uc, dropoffs, ledger, outbox, _payouts = _make_harness(provider)
    d_id = await _add_dropoff(dropoffs)

    attempt1 = await uc.execute(d_id)
    assert attempt1.status == PayoutStatus.FAILED
    assert attempt1.attempts == 1
    d_after_1 = await dropoffs.get(d_id)
    assert d_after_1 is not None and d_after_1.status == DropoffStatus.PAYOUT_FAILED

    attempt2 = await uc.execute(d_id)
    assert attempt2.status == PayoutStatus.FAILED
    assert attempt2.attempts == 2

    attempt3 = await uc.execute(d_id)
    assert attempt3.status == PayoutStatus.SENT
    assert attempt3.attempts == 3
    assert provider.paid_count == 1

    # Exactly 1 PAYOUT_SENT ledger entry and 1 SMS outbox row (plus the 2 retry jobs).
    entries = await ledger.list_entries()
    assert len(entries) == 1
    assert entries[0].event_type == LedgerEventType.PAYOUT_SENT
    msgs = await outbox.claim_batch(limit=10)
    sms_msgs = [m for m in msgs if m.topic == OutboxTopic.SMS_SEND]
    retry_msgs = [m for m in msgs if m.topic == OutboxTopic.PAYOUT_RETRY]
    assert len(sms_msgs) == 1
    assert len(retry_msgs) == 2


async def test_composite_router_dispatches_voucher_and_simulated() -> None:
    composite = CompositePayoutProvider(
        mobile_money_provider=SimulatedPayoutProvider(),
        voucher_provider=VoucherPayoutProvider(),
    )
    uc, dropoffs, _ledger, _outbox, _payouts = _make_harness(composite)

    bkash_id = await _add_dropoff(dropoffs, reward=RewardType.BKASH)
    voucher_id = await _add_dropoff(dropoffs, reward=RewardType.DISCOUNT)

    r_bkash = await uc.execute(bkash_id)
    r_voucher = await uc.execute(voucher_id)

    assert r_bkash.provider == PayoutProviderKind.SIMULATED
    assert r_bkash.provider_ref is not None and r_bkash.provider_ref.startswith("SIM-")
    assert r_voucher.provider == PayoutProviderKind.VOUCHER
    assert r_voucher.provider_ref is not None and r_voucher.provider_ref.startswith("VCH-")


async def test_bkash_sandbox_adapter_handles_success_and_http_failure() -> None:
    def _ok_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/token/grant"):
            return httpx.Response(200, json={"id_token": "tok-123"})
        return httpx.Response(200, json={"trxID": "BKASH-TRX-991"})

    ok_adapter = BkashSandboxPayoutProvider(
        base_url="https://sandbox.bkash.example",
        app_key="key",
        app_secret="secret",
        username="u",
        password="p",
        transport=httpx.MockTransport(_ok_handler),
    )
    req = PayoutRequest(
        dropoff_id=uuid4(),
        idempotency_key="payout:bkash-test-1",
        amount_bdt=Taka(Decimal("34.00")),
        msisdn=Phone("01712-344521"),
        reward=RewardType.BKASH,
    )
    ok_res = await ok_adapter.pay(req)
    assert ok_res.status == PayoutStatus.SENT
    assert ok_res.provider == PayoutProviderKind.BKASH_SANDBOX
    assert ok_res.provider_ref == "BKASH-TRX-991"
    assert ok_res.simulated is False

    def _err_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"statusMessage": "Downstream busy"})

    err_adapter = BkashSandboxPayoutProvider(
        base_url="https://sandbox.bkash.example",
        app_key="key",
        app_secret="secret",
        username="u",
        password="p",
        transport=httpx.MockTransport(_err_handler),
    )
    err_res = await err_adapter.pay(req)
    assert err_res.status == PayoutStatus.FAILED
    assert err_res.error is not None
