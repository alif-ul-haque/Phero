"""Unit tests for BE-10: Bangla SMS templates, Twilio adapter, and outbox worker loop."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import httpx

from phero.application.ports.dropoffs import DropoffRecord
from phero.application.ports.sms import SmsMessage
from phero.application.use_cases.outbox_processor import ProcessOutboxBatch
from phero.application.use_cases.payouts import ExecutePayout
from phero.config import Settings
from phero.container import Container
from phero.domain.services.sms_templates import (
    render_held_sms,
    render_payout_sms,
    render_rejected_sms,
    to_bangla_digits,
)
from phero.domain.values import (
    DropoffStatus,
    Kg,
    LedgerEventType,
    OutboxTopic,
    Phone,
    RewardType,
)
from phero.infrastructure.outbox.worker import run_worker_loop
from phero.infrastructure.sms.twilio import TwilioSmsSender
from tests.fakes.auth import DEMO_SHOP_ID, FakeAuthRepository, FakePasswordHasher
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.network import (
    DEMO_COLLECTOR_ID,
    FakeCollectorRepository,
    FakeCompanyRepository,
    FakeShopRepository,
)
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.payout import FakePayoutProvider, FakePayoutRepository
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage
from tests.fakes.uow import FakeUnitOfWork


def test_bangla_sms_templates_format_bangla_digits_and_simulated_badge() -> None:
    assert to_bangla_digits("2.80") == "২.৮০"

    msg = render_payout_sms(
        dropoff_code="D-1043",
        typed_kg=Decimal("2.800"),
        amount_bdt=Decimal("34.00"),
        month_income_bdt=Decimal("420.00"),
        simulated=True,
    )
    assert "D-1043" in msg
    assert "২.৮ কেজি" in msg
    assert "৩৪ টাকা" in msg
    assert "৪২০ টাকা" in msg
    assert "[সিমুলেটেড]" in msg

    real_msg = render_payout_sms(
        dropoff_code="D-1043",
        typed_kg=Decimal("2.800"),
        amount_bdt=Decimal("34.00"),
        simulated=False,
    )
    assert "[সিমুলেটেড]" not in real_msg
    assert "D-1043" in render_held_sms(dropoff_code="D-1043")
    assert "D-1043" in render_rejected_sms(dropoff_code="D-1043")


async def test_twilio_sms_adapter_success_idempotency_and_failure() -> None:
    calls = 0

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.url.path.endswith("/Accounts/AC123/Messages.json")
        return httpx.Response(201, json={"sid": "SM999111"})

    sender = TwilioSmsSender(
        account_sid="AC123",
        auth_token="tok-secret",
        from_number="+15005550006",
        transport=httpx.MockTransport(_ok_handler),
    )
    sms = SmsMessage(
        to=Phone("01712-344521"),
        body="ফেরো: ৩৪ টাকা পাঠানো হয়েছে।",
        idempotency_key="sms:payout:D-1043",
    )
    r1 = await sender.send(sms)
    r2 = await sender.send(sms)
    assert r1.sent is True
    assert r1.provider_ref == "SM999111"
    assert r1.simulated is False
    assert r2 == r1
    assert calls == 1

    def _err_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"message": "Twilio unavailable"})

    failing = TwilioSmsSender(
        account_sid="AC123",
        auth_token="tok-secret",
        from_number="+15005550006",
        transport=httpx.MockTransport(_err_handler),
    )
    err_res = await failing.send(sms)
    assert err_res.sent is False
    assert err_res.error is not None


async def test_outbox_worker_drains_payout_retries_and_sends_one_bangla_sms_at08() -> None:
    dropoffs = FakeDropoffRepository()
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    payouts = FakePayoutRepository()
    collectors = FakeCollectorRepository.with_demo_collector()
    payout_provider = FakePayoutProvider(fail_next_n=2)
    sms_sender = FakeSmsSender()

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox, payouts=payouts)

    execute_payout = ExecutePayout(
        uow_factory=_uow_factory,
        collector_repo=collectors,
        payout_provider=payout_provider,
        payout_tk_per_kg=Decimal("12"),
        commission_tk_per_kg=Decimal("3"),
        retry_backoff_base_s=0,
    )
    processor = ProcessOutboxBatch(
        uow_factory=_uow_factory,
        collector_repo=collectors,
        sms_sender=sms_sender,
        execute_payout=execute_payout,
        retry_backoff_base_s=0,
    )

    dropoff_id = uuid4()
    await dropoffs.add(
        DropoffRecord(
            id=dropoff_id,
            code="D-1043",
            shop_id=DEMO_SHOP_ID,
            collector_id=DEMO_COLLECTOR_ID,
            typed_kg=Kg(Decimal("2.800")),
            all_items_on_mat=False,
            reward=RewardType.BKASH,
            status=DropoffStatus.APPROVED,
            idempotency_key="idem:at08-worker",
            received_at=datetime.now(UTC),
            decided_at=datetime.now(UTC),
        )
    )

    # Attempt 1 fails -> schedules payout.retry in outbox.
    await execute_payout.execute(dropoff_id)
    assert payout_provider.paid_count == 0

    # Tick 1 drains payout.retry (attempt 2 fails -> schedules another payout.retry).
    t1 = await processor.execute()
    assert t1.claimed == 1 and t1.succeeded == 1
    assert payout_provider.paid_count == 0

    # Tick 2 drains payout.retry (attempt 3 succeeds -> marks paid + enqueues sms.send).
    t2 = await processor.execute()
    assert t2.claimed == 1 and t2.succeeded == 1
    assert payout_provider.paid_count == 1

    # Tick 3 drains sms.send -> delivers exactly 1 Bangla SMS.
    t3 = await processor.execute()
    assert t3.claimed == 1 and t3.succeeded == 1
    assert len(sms_sender.sent_messages) == 1
    assert "৩৪ টাকা" in sms_sender.sent_messages[0].body
    assert "২.৮ কেজি" in sms_sender.sent_messages[0].body

    # Tick 4 sees empty queue -> no duplicate SMS or payouts.
    t4 = await processor.execute()
    assert t4.claimed == 0
    assert len(sms_sender.sent_messages) == 1
    entries = await ledger.list_entries()
    assert [e.event_type for e in entries] == [LedgerEventType.PAYOUT_SENT]


async def test_outbox_retries_failed_sms_without_duplicates_and_worker_loop_stops() -> None:
    dropoffs = FakeDropoffRepository()
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    payouts = FakePayoutRepository()
    collectors = FakeCollectorRepository.with_demo_collector()
    sms_sender = FakeSmsSender(fail_next_n=1)

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox, payouts=payouts)

    execute_payout = ExecutePayout(
        uow_factory=_uow_factory,
        collector_repo=collectors,
        payout_provider=FakePayoutProvider(),
        payout_tk_per_kg=Decimal("12"),
        commission_tk_per_kg=Decimal("3"),
    )
    processor = ProcessOutboxBatch(
        uow_factory=_uow_factory,
        collector_repo=collectors,
        sms_sender=sms_sender,
        execute_payout=execute_payout,
        retry_backoff_base_s=0,
    )

    await outbox.enqueue(
        OutboxTopic.SMS_SEND,
        {
            "idempotency_key": "sms:retry-test",
            "dropoff_code": "D-1099",
            "collector_id": str(DEMO_COLLECTOR_ID),
            "typed_kg": "2.800",
            "amount_bdt": "34.00",
            "simulated": True,
        },
    )

    # First tick: SMS provider fails -> outbox re-queues for retry.
    first = await processor.execute()
    assert first.retried == 1
    assert len(sms_sender.sent_messages) == 0

    # Second tick: SMS succeeds once; third tick is empty.
    second = await processor.execute()
    assert second.succeeded == 1
    assert len(sms_sender.sent_messages) == 1
    assert (await processor.execute()).claimed == 0

    # Verify worker loop exits cleanly when stop_event is triggered.
    container = Container.from_settings(
        Settings(app_env="test"),
        auth_repo=FakeAuthRepository.with_demo_users(),
        shop_repo=FakeShopRepository.with_demo_shop(),
        collector_repo=collectors,
        company_repo=FakeCompanyRepository.with_demo_company(),
        uow_factory=_uow_factory,
        storage=FakeObjectStorage(),
        password_hasher=FakePasswordHasher(),
        sms_sender=sms_sender,
        payout_provider=FakePayoutProvider(),
    )
    stop = asyncio.Event()
    stop.set()
    await run_worker_loop(container, poll_interval_s=0.01, stop_event=stop)
