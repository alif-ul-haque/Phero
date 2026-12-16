"""Tests for outbox worker hardening (Part A) and agent-support ports/repos (Part B)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from phero.application.ports.dropoffs import (
    DetectionRecord,
    DropoffImageRecord,
    DropoffRecord,
    DropoffRepository,
)
from phero.application.ports.integrity_queries import IntegrityQueryRepository
from phero.application.ports.payout import PayoutRequest, PayoutResult
from phero.application.ports.pipeline import AgentTelemetryRepository
from phero.application.ports.uow import UnitOfWork
from phero.application.use_cases.outbox_processor import ProcessOutboxBatch
from phero.application.use_cases.payouts import ExecutePayout
from phero.config import Settings
from phero.domain.values import (
    DropoffStatus,
    Kg,
    OutboxTopic,
    PayoutProviderKind,
    PayoutStatus,
    RewardType,
)
from phero.infrastructure.db.repositories.dropoffs import SqlAlchemyDropoffRepository
from phero.infrastructure.db.repositories.integrity_queries import (
    SqlAlchemyIntegrityQueryRepository,
)
from phero.infrastructure.db.repositories.telemetry import SqlAlchemyAgentTelemetryRepository
from tests.fakes.auth import DEMO_SHOP_ID
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.integrity_queries import FakeIntegrityQueryRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.network import DEMO_COLLECTOR_ID, FakeCollectorRepository, FakeShopRepository
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.payout import FakePayoutProvider, FakePayoutRepository
from tests.fakes.pipeline import FakeAgentTelemetryRepository
from tests.fakes.sms import FakeSmsSender
from tests.fakes.uow import FakeUnitOfWork


class _FlakyConnectionPayoutProvider:
    """PayoutProvider that raises ConnectionError once, then succeeds."""

    def __init__(self) -> None:
        self.calls = 0

    async def pay(self, req: PayoutRequest) -> PayoutResult:
        self.calls += 1
        if self.calls == 1:
            raise ConnectionError("bKash sandbox unreachable")
        return PayoutResult(
            provider=PayoutProviderKind.SIMULATED,
            status=PayoutStatus.SENT,
            amount_bdt=req.amount_bdt,
            provider_ref="SIM-RECOVERED-1",
            simulated=True,
        )


def _make_dropoff(
    *,
    code: str,
    status: DropoffStatus = DropoffStatus.RECEIVED,
    typed_kg: Decimal = Decimal("2.800"),
    received_at: datetime | None = None,
    decided_at: datetime | None = None,
    shop_id: UUID | None = None,
    collector_id: UUID | None = None,
) -> DropoffRecord:
    now = received_at or datetime.now(UTC)
    return DropoffRecord(
        id=uuid4(),
        code=code,
        shop_id=shop_id or DEMO_SHOP_ID,
        collector_id=collector_id or DEMO_COLLECTOR_ID,
        typed_kg=Kg(typed_kg),
        all_items_on_mat=False,
        reward=RewardType.BKASH,
        status=status,
        idempotency_key=f"idem:{code}:{uuid4()}",
        received_at=now,
        decided_at=decided_at,
    )


async def test_outbox_worker_survives_connection_error_and_retries_to_success() -> None:
    dropoffs = FakeDropoffRepository()
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    payouts = FakePayoutRepository()
    collectors = FakeCollectorRepository.with_demo_collector()
    flaky_provider = _FlakyConnectionPayoutProvider()
    sms_sender = FakeSmsSender()

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox, payouts=payouts)

    execute_payout = ExecutePayout(
        uow_factory=_uow_factory,
        collector_repo=collectors,
        payout_provider=flaky_provider,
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

    dropoff = _make_dropoff(code="D-2001", status=DropoffStatus.APPROVED)
    await dropoffs.add(dropoff)
    await outbox.enqueue(OutboxTopic.PAYOUT_RETRY, {"dropoff_id": str(dropoff.id), "attempt": 1})

    # Tick 1: pay() raises ConnectionError -> worker does NOT crash and schedules retry.
    t1 = await processor.execute()
    assert t1.claimed == 1
    assert t1.retried == 1
    assert t1.succeeded == 0
    assert flaky_provider.calls == 1

    # Tick 2: retry runs, succeeds, marks drop-off PAID, and queues SMS.
    t2 = await processor.execute()
    assert t2.claimed == 1
    assert t2.succeeded == 1
    assert flaky_provider.calls == 2
    saved = await dropoffs.get(dropoff.id)
    assert saved is not None and saved.status == DropoffStatus.PAID

    # Tick 3: drains SMS cleanly.
    t3 = await processor.execute()
    assert t3.claimed == 1 and t3.succeeded == 1
    assert len(sms_sender.sent_messages) == 1


async def test_outbox_reclaims_stale_processing_jobs_after_timeout() -> None:
    now = [datetime(2026, 12, 16, 10, 0, 0, tzinfo=UTC)]
    outbox = FakeOutboxRepository(clock=lambda: now[0])

    await outbox.enqueue(OutboxTopic.SMS_SEND, {"dropoff_code": "D-2002"})
    first_claim = await outbox.claim_batch(limit=5, stale_processing_after_s=300)
    assert len(first_claim) == 1
    assert first_claim[0].attempts == 1

    # Still within the 300s processing lease -> another worker must NOT claim it.
    now[0] += timedelta(seconds=120)
    assert await outbox.claim_batch(limit=5, stale_processing_after_s=300) == []

    # Past 300s lease -> stuck 'processing' job is automatically reclaimed.
    now[0] += timedelta(seconds=181)
    reclaimed = await outbox.claim_batch(limit=5, stale_processing_after_s=300)
    assert len(reclaimed) == 1
    assert reclaimed[0].id == first_claim[0].id
    assert reclaimed[0].attempts == 2


async def test_execute_payout_retry_enqueue_respects_delay_s() -> None:
    now = [datetime(2026, 12, 16, 12, 0, 0, tzinfo=UTC)]
    dropoffs = FakeDropoffRepository()
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository(clock=lambda: now[0])
    payouts = FakePayoutRepository()
    collectors = FakeCollectorRepository.with_demo_collector()
    provider = FakePayoutProvider(fail_next_n=1)

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox, payouts=payouts)

    uc = ExecutePayout(
        uow_factory=_uow_factory,
        collector_repo=collectors,
        payout_provider=provider,
        payout_tk_per_kg=Decimal("12"),
        commission_tk_per_kg=Decimal("3"),
        retry_backoff_base_s=30,
        clock=lambda: now[0],
    )
    dropoff = _make_dropoff(code="D-2003", status=DropoffStatus.APPROVED, received_at=now[0])
    await dropoffs.add(dropoff)

    res = await uc.execute(dropoff.id)
    assert res.status == PayoutStatus.FAILED

    # Immediately claiming returns nothing because available_at is now + 30s.
    assert await outbox.claim_batch(limit=10) == []

    # Still blocked at +29s.
    now[0] += timedelta(seconds=29)
    assert await outbox.claim_batch(limit=10) == []

    # Claimable once the 30s backoff elapses.
    now[0] += timedelta(seconds=2)
    claimed = await outbox.claim_batch(limit=10)
    assert len(claimed) == 1
    assert claimed[0].topic == OutboxTopic.PAYOUT_RETRY
    assert claimed[0].payload["retry_after_s"] == 30


async def test_agent_support_images_detections_processing_bin_and_telemetry() -> None:
    shops = FakeShopRepository.with_demo_shop()
    dropoffs = FakeDropoffRepository(shops=shops)
    fake_uow = FakeUnitOfWork(dropoffs=dropoffs)
    uow: UnitOfWork = fake_uow
    repo_proto: DropoffRepository = dropoffs
    telemetry: AgentTelemetryRepository = FakeAgentTelemetryRepository()

    dropoff = _make_dropoff(code="D-2004", status=DropoffStatus.RECEIVED)
    mat_img = DropoffImageRecord(
        id=uuid4(),
        dropoff_id=dropoff.id,
        kind="mat",
        attempt=0,
        storage_key=f"dropoffs/{dropoff.id}/mat_0.jpg",
        sha256="a" * 64,
        width=1280,
        height=720,
    )
    scale_img = DropoffImageRecord(
        id=uuid4(),
        dropoff_id=dropoff.id,
        kind="scale",
        attempt=0,
        storage_key=f"dropoffs/{dropoff.id}/scale_0.jpg",
        sha256="b" * 64,
        width=1280,
        height=720,
    )

    async with uow:
        await uow.dropoffs.add(dropoff)
        await uow.dropoffs.add_images(dropoff.id, [mat_img, scale_img])
        await uow.commit()

    # 1. Read images & persist pHash.
    images = await repo_proto.list_images(dropoff.id)
    assert [i.kind for i in images] == ["mat", "scale"]
    await repo_proto.update_image_phash(mat_img.id, 123456789)
    updated_images = await repo_proto.list_images(dropoff.id)
    assert updated_images[0].phash_masked == 123456789

    # 2. Mark processing with agent thread ID.
    processing = await repo_proto.mark_processing(
        dropoff.id, agent_thread_id=f"dropoff:{dropoff.id}"
    )
    assert processing.status == DropoffStatus.PROCESSING
    assert processing.agent_thread_id == f"dropoff:{dropoff.id}"

    # 3. Save detections.
    det = DetectionRecord(
        id=uuid4(),
        image_id=mat_img.id,
        cls="sachet_packet",
        conf=0.92,
        x1=10.0,
        y1=20.0,
        x2=110.0,
        y2=140.0,
        model_version="yolo-stub-v0",
        brand_conf=0.88,
        brand_source="classifier",
    )
    await repo_proto.save_detections(dropoff.id, [det])
    assert dropoffs.get_detections(dropoff.id) == [det]

    # 4. Atomic add_shop_bin_kg: rolls back on error, commits cleanly on success.
    initial_shop = await shops.get(DEMO_SHOP_ID)
    assert initial_shop is not None
    initial_bin = initial_shop.bin_current_kg

    with pytest.raises(RuntimeError, match="abort"):
        async with uow:
            await uow.dropoffs.add_shop_bin_kg(DEMO_SHOP_ID, Kg(Decimal("2.800")))
            raise RuntimeError("abort")

    after_rollback = await shops.get(DEMO_SHOP_ID)
    assert after_rollback is not None and after_rollback.bin_current_kg == initial_bin

    async with uow:
        new_bin = await uow.dropoffs.add_shop_bin_kg(DEMO_SHOP_ID, Kg(Decimal("2.800")))
        await uow.commit()
    assert new_bin == Kg(initial_bin.value + Decimal("2.800"))

    # 5. AgentTelemetryRepository writes agent_runs & agent_steps readable by SSE.
    now = datetime.now(UTC)
    run_id = await telemetry.start_run(
        graph="dropoff_agent",
        thread_id=f"dropoff:{dropoff.id}",
        entity_id=dropoff.id,
    )
    step1 = await telemetry.record_step(
        run_id,
        node="quality_gate",
        started_at=now,
        duration_ms=42,
        ok=True,
        summary={"mat_found": True},
    )
    step2 = await telemetry.record_step(
        run_id,
        node="detect",
        started_at=now,
        duration_ms=310,
        ok=True,
        summary={"items": 18},
    )
    await telemetry.finish_run(run_id, status="completed", total_ms=352, outcome="paid")

    sse_steps = await telemetry.list_steps_for_dropoff(dropoff.id)
    assert [s.node for s in sse_steps] == ["quality_gate", "detect"]
    assert await telemetry.list_steps_for_dropoff(dropoff.id, after_id=step1.id) == [step2]


async def test_integrity_query_repository_duplicates_caps_and_velocity() -> None:
    base_time = datetime(2026, 12, 16, 8, 0, 0, tzinfo=UTC)
    dropoffs = FakeDropoffRepository()
    queries: IntegrityQueryRepository = FakeIntegrityQueryRepository(dropoffs)

    other_shop = uuid4()
    other_collector = uuid4()

    d_old = _make_dropoff(
        code="D-3001",
        status=DropoffStatus.PAID,
        typed_kg=Decimal("4.500"),
        received_at=base_time - timedelta(hours=30),
        decided_at=base_time - timedelta(hours=29),
    )
    d_today_1 = _make_dropoff(
        code="D-3002",
        status=DropoffStatus.PAID,
        typed_kg=Decimal("3.200"),
        received_at=base_time + timedelta(minutes=10),
        decided_at=base_time + timedelta(minutes=12),
    )
    d_today_2 = _make_dropoff(
        code="D-3003",
        status=DropoffStatus.HELD,
        typed_kg=Decimal("5.000"),
        received_at=base_time + timedelta(minutes=20),
        decided_at=base_time + timedelta(minutes=21),
    )
    d_other = _make_dropoff(
        code="D-3004",
        status=DropoffStatus.APPROVED,
        typed_kg=Decimal("2.000"),
        received_at=base_time + timedelta(minutes=30),
        decided_at=base_time + timedelta(minutes=31),
        shop_id=other_shop,
        collector_id=other_collector,
    )
    for d in (d_old, d_today_1, d_today_2, d_other):
        await dropoffs.add(d)

    img_old = DropoffImageRecord(
        id=uuid4(),
        dropoff_id=d_old.id,
        kind="mat",
        attempt=0,
        storage_key="dropoffs/old/mat.jpg",
        sha256="1" * 64,
        phash_masked=111111,
    )
    img_today = DropoffImageRecord(
        id=uuid4(),
        dropoff_id=d_today_1.id,
        kind="mat",
        attempt=0,
        storage_key="dropoffs/today/mat.jpg",
        sha256="2" * 64,
        phash_masked=222222,
    )
    await dropoffs.add_images(d_old.id, [img_old])
    await dropoffs.add_images(d_today_1.id, [img_today])

    # Exact SHA-256 duplicate lookup + exclude_dropoff_id.
    found = await queries.find_image_by_sha256("1" * 64)
    assert found is not None and found.dropoff_code == "D-3001"
    assert await queries.find_image_by_sha256("1" * 64, exclude_dropoff_id=d_old.id) is None

    # Recent pHashes window filter + exclude_dropoff_id.
    recent = await queries.list_recent_phashes(since=base_time)
    assert [m.phash_masked for m in recent] == [222222]
    assert await queries.list_recent_phashes(since=base_time, exclude_dropoff_id=d_today_1.id) == []

    # Collector verified kg today counts only approved/paid since window (excludes HELD & old).
    verified_kg = await queries.get_collector_verified_kg_since(DEMO_COLLECTOR_ID, since=base_time)
    assert verified_kg == Kg(Decimal("3.200"))

    # Velocity counters per collector and per shop.
    assert await queries.count_collector_dropoffs_since(DEMO_COLLECTOR_ID, since=base_time) == 2
    assert await queries.count_shop_dropoffs_since(DEMO_SHOP_ID, since=base_time) == 2
    assert await queries.count_shop_dropoffs_since(other_shop, since=base_time) == 1


def test_new_agent_settings_defaults_and_sqlalchemy_protocol_conformance() -> None:
    settings = Settings(app_env="test")
    assert settings.full_batch_max_kg == Decimal("1.5")
    assert settings.unknown_share_warn == Decimal("0.60")

    # Static type check ensuring all SQLAlchemy adapters satisfy their port Protocols.
    def _assert_protocols(
        dropoffs: SqlAlchemyDropoffRepository,
        telemetry: SqlAlchemyAgentTelemetryRepository,
        integrity: SqlAlchemyIntegrityQueryRepository,
    ) -> tuple[DropoffRepository, AgentTelemetryRepository, IntegrityQueryRepository]:
        return dropoffs, telemetry, integrity

    assert callable(_assert_protocols)
