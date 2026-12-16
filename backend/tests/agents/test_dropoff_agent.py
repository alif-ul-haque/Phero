"""Every path of the drop-off agent, run end to end with fake models (AG-01, FR-DEC)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4, uuid5

import pytest
from langgraph.types import Command

from phero.application.ports.dropoffs import DropoffRecord
from phero.application.ports.ml import (
    Box,
    BrandPrediction,
    Detection,
    ImageRef,
    IntegrityReport,
    QualityResult,
)
from phero.application.use_cases.outbox_processor import ProcessOutboxBatch
from phero.application.use_cases.payouts import ExecutePayout
from phero.application.use_cases.reviews import ReviewDropoff
from phero.domain.model.verification import BrandSource, CheckResult, DetectorClass
from phero.domain.reason_codes import ReasonCode
from phero.domain.services.attribution import SkuWeight, WeightTable
from phero.domain.services.plausibility import PlausibilityLimits
from phero.domain.services.sms_templates import render_held_sms, render_rejected_sms
from phero.domain.values import (
    DropoffStatus,
    EprCategory,
    GeoPoint,
    Kg,
    OutboxTopic,
    PayoutStatus,
    RewardType,
)
from phero.infrastructure.ai.agent.dropoff import (
    DropoffNodes,
    DropoffRules,
    NodeTimeouts,
    build_dropoff_agent,
)
from phero.infrastructure.ai.agent.memory import in_memory_checkpointer
from tests.fakes.auth import DEMO_ADMIN_USER_ID, DEMO_SHOP_ID
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.ml import (
    FakeBrandRecognizer,
    FakeDetector,
    FakeIntegrityChecker,
    FakeQualityGate,
    FakeWeightTableSource,
)
from tests.fakes.network import DEMO_COLLECTOR_ID, FakeCollectorRepository
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.payout import FakePayoutProvider, FakePayoutRepository
from tests.fakes.sms import FakeSmsSender
from tests.fakes.uow import FakeUnitOfWork

SUNSILK, PRAN = uuid5(UUID(int=0), "sunsilk"), uuid5(UUID(int=0), "pran")
SACHET, BOTTLE = DetectorClass.SACHET_PACKET, DetectorClass.PET_BOTTLE
BLURRED = QualityResult(ok=False, codes=(ReasonCode.QUALITY_BLUR,))
GOOD = QualityResult(ok=True)

WEIGHTS = WeightTable(
    [
        SkuWeight(uuid4(), SUNSILK, SACHET, EprCategory.FLEXIBLE, Decimal("2.5")),
        SkuWeight(uuid4(), PRAN, BOTTLE, EprCategory.RIGID, Decimal("20")),
    ],
    fallback_g=dict.fromkeys(DetectorClass, Decimal("5")),
)


def _item(cls: DetectorClass) -> Detection:
    return Detection(cls=cls, conf=0.9, box=Box(0.1, 0.1, 0.2, 0.2))


def _brand(brand_id: UUID | None) -> BrandPrediction:
    if brand_id is None:
        return BrandPrediction(None, 0.4, BrandSource.UNKNOWN)
    return BrandPrediction(brand_id, 0.95, BrandSource.CLASSIFIER)


def _duplicate() -> FakeIntegrityChecker:
    check = CheckResult.raised(ReasonCode.DUP_EXACT)
    return FakeIntegrityChecker(IntegrityReport(checks=(check,)))


def _over_cap() -> FakeIntegrityChecker:
    check = CheckResult.raised(ReasonCode.OVER_DAILY_CAP, value="25.000", threshold="15")
    return FakeIntegrityChecker(IntegrityReport(checks=(check,), anomaly_score=0.2))


@dataclass
class World:
    """One drop-off, fake models and an in-memory database around the real agent.

    The mat shows 10 Sunsilk sachets (25 g), 2 Pran bottles (40 g) and 3 unknown sachets (7.5 g).
    """

    quality: FakeQualityGate = field(default_factory=lambda: FakeQualityGate(GOOD))
    detector: FakeDetector = field(
        default_factory=lambda: FakeDetector([_item(SACHET)] * 13 + [_item(BOTTLE)] * 2)
    )
    brands: FakeBrandRecognizer = field(
        default_factory=lambda: FakeBrandRecognizer(
            [_brand(SUNSILK)] * 10 + [_brand(None)] * 3 + [_brand(PRAN)] * 2
        )
    )
    integrity: FakeIntegrityChecker = field(default_factory=FakeIntegrityChecker)
    weights: FakeWeightTableSource = field(default_factory=lambda: FakeWeightTableSource(WEIGHTS))
    provider: FakePayoutProvider = field(default_factory=FakePayoutProvider)
    timeouts: NodeTimeouts | None = None
    typed_kg: str = "2.0"
    all_items_on_mat: bool = False
    gps: GeoPoint | None = None
    uow_wrapper: Callable[[FakeUnitOfWork], Any] = lambda uow: uow

    def __post_init__(self) -> None:
        self.dropoff_id = uuid4()
        self.dropoffs = FakeDropoffRepository()
        self.ledger = FakeLedgerRepository()
        self.outbox = FakeOutboxRepository()
        self.payouts = FakePayoutRepository()
        self.config: Any = {"configurable": {"thread_id": str(self.dropoff_id)}}
        self.execute_payout = ExecutePayout(
            uow_factory=self.uow,
            collector_repo=FakeCollectorRepository.with_demo_collector(),
            payout_provider=self.provider,
            payout_tk_per_kg=Decimal("12"),
            commission_tk_per_kg=Decimal("3"),
        )
        nodes = DropoffNodes(
            quality_gate=self.quality,
            detector=self.detector,
            brand_recognizer=self.brands,
            weight_tables=self.weights,
            integrity_checker=self.integrity,
            uow_factory=self.uow,
            execute_payout=self.execute_payout,
            rules=DropoffRules(
                max_retakes=2,
                plausibility=PlausibilityLimits(Decimal("0.6"), Decimal("1.8"), Decimal("1.5")),
                unknown_share_warn=Decimal("0.60"),
            ),
            timeouts=self.timeouts,
        )
        self.agent = build_dropoff_agent(nodes, checkpointer=in_memory_checkpointer())

    def uow(self) -> Any:
        return self.uow_wrapper(
            FakeUnitOfWork(
                dropoffs=self.dropoffs,
                ledger=self.ledger,
                outbox=self.outbox,
                payouts=self.payouts,
            )
        )

    async def submit(self) -> dict[str, Any]:
        now = datetime.now(UTC)
        await self.dropoffs.add(
            DropoffRecord(
                id=self.dropoff_id,
                code="D-1043",
                shop_id=DEMO_SHOP_ID,
                collector_id=DEMO_COLLECTOR_ID,
                typed_kg=Kg(Decimal(self.typed_kg)),
                all_items_on_mat=self.all_items_on_mat,
                reward=RewardType.BKASH,
                status=DropoffStatus.PROCESSING,
                idempotency_key="idem-1",
                received_at=now,
            )
        )
        return await self._run(
            {
                "dropoff_id": self.dropoff_id,
                "dropoff_code": "D-1043",
                "shop_id": DEMO_SHOP_ID,
                "shop_code": "S-014",
                "collector_id": DEMO_COLLECTOR_ID,
                "collector_code": "P-0217",
                "typed_kg": Kg(Decimal(self.typed_kg)),
                "all_items_on_mat": self.all_items_on_mat,
                "mat_image": ImageRef("mat_0.jpg", "a" * 64),
                "scale_image": ImageRef("scale_0.jpg", "b" * 64),
                "gps": self.gps,
                "received_at": now,
                "exif_taken_at": None,
                "retakes": 0,
            }
        )

    async def retake(self, attempt: int) -> dict[str, Any]:
        """Resume with the payload that Arif's SubmitRetake use case produces."""
        return await self._run(
            Command(
                resume={
                    "kind": "retake",
                    "attempt": attempt,
                    "mat_image": {"storage_key": f"mat_{attempt}.jpg", "sha256": "c" * 64},
                    "exif_taken_at": None,
                }
            )
        )

    async def review(self, decision: str) -> dict[str, Any]:
        """Decide through Arif's real ReviewDropoff use case, then resume as the API does."""
        outcome = await ReviewDropoff(uow_factory=self.uow).execute(
            dropoff_id=self.dropoff_id,
            reviewer_id=DEMO_ADMIN_USER_ID,
            decision=decision,
            note="Wet sachets, weight fine",
        )
        return await self._run(Command(resume=outcome.resume_payload))

    async def _run(self, value: Any) -> dict[str, Any]:
        result: dict[str, Any] = await self.agent.ainvoke(value, self.config)
        return result

    async def record(self) -> DropoffRecord:
        record = await self.dropoffs.get(self.dropoff_id)
        assert record is not None
        return record

    async def status(self) -> DropoffStatus:
        return (await self.record()).status

    async def events(self) -> list[str]:
        assert (await self.ledger.verify()).ok
        return [e.event_type.value for e in await self.ledger.list_entries()]

    async def outbox_topics(self) -> list[OutboxTopic]:
        return [m.topic for m in await self.outbox.claim_batch(limit=10)]

    async def sent_sms(self) -> list[str]:
        """Let Arif's real outbox worker send what the agent queued, and return the texts."""
        sender = FakeSmsSender()
        await ProcessOutboxBatch(
            uow_factory=self.uow,
            collector_repo=FakeCollectorRepository.with_demo_collector(),
            sms_sender=sender,
            execute_payout=self.execute_payout,
        ).execute()
        return [message.body for message in sender.sent_messages]


def _nodes(state: dict[str, Any]) -> list[str]:
    return [step.node for step in state["steps"]]


async def test_pay_splits_the_weight_and_pays_once() -> None:
    world = World()
    state = await world.submit()

    assert _nodes(state) == [
        "quality_gate",
        "detect",
        "attribute_brands",
        "check_weight",
        "check_integrity",
        "decide",
        "accept",
        "payout",
        "notify",
    ]
    record = await world.record()
    assert record.status is DropoffStatus.PAID
    assert str(record.payout_bdt) == "24.00"
    assert await world.events() == ["DROPOFF_ACCEPTED", "PAYOUT_SENT"]
    assert await world.outbox_topics() == [OutboxTopic.SMS_SEND]

    # 25 g + 40 g + 7.5 g = 72.5 g on the mat, scaled up to the typed 2 kg.
    kg = {s.brand_id: s.kg.value for s in world.dropoffs.get_shares(world.dropoff_id)}
    assert kg == {SUNSILK: Decimal("0.690"), PRAN: Decimal("1.103"), None: Decimal("0.207")}
    assert state["model_versions"] == {"detector": "fake-detector-1", "brand": "fake-brand-1"}


async def test_duplicate_photo_is_blocked_without_money_at02() -> None:
    world = World(integrity=_duplicate())
    state = await world.submit()

    assert _nodes(state)[-2:] == ["close_blocked", "notify"]
    assert await world.status() is DropoffStatus.BLOCKED
    assert await world.events() == ["DROPOFF_BLOCKED"]
    assert world.dropoffs.get_shares(world.dropoff_id) == []
    assert world.provider.calls == []
    assert await world.sent_sms() == [render_rejected_sms(dropoff_code="D-1043")]


async def test_hold_pauses_then_approval_pays_without_detecting_again_at04() -> None:
    world = World(integrity=_over_cap(), typed_kg="25")
    paused = await world.submit()

    assert paused["__interrupt__"][0].value["reasons"] == ("OVER_DAILY_CAP",)
    assert await world.status() is DropoffStatus.HELD
    assert await world.events() == ["DROPOFF_HELD"]
    assert world.provider.calls == []
    assert [c.code for c in world.dropoffs.get_checks(world.dropoff_id)][-1] == "OVER_DAILY_CAP"

    state = await world.review("approve")

    assert world.detector.calls == 1
    assert world.brands.calls == 1
    assert _nodes(state).count("detect") == 1
    assert await world.status() is DropoffStatus.PAID
    assert world.provider.paid_count == 1
    assert len(await world.sent_sms()) == 2  # "held", then "paid"
    assert await world.events() == [
        "DROPOFF_HELD",
        "REVIEW_DECIDED",
        "DROPOFF_ACCEPTED",
        "PAYOUT_SENT",
    ]


async def test_hold_then_rejection_pays_nothing_at05() -> None:
    world = World(integrity=_over_cap())
    await world.submit()
    state = await world.review("reject")

    assert _nodes(state)[-2:] == ["close_rejected", "notify"]
    assert await world.status() is DropoffStatus.REJECTED
    assert await world.events() == ["DROPOFF_HELD", "REVIEW_DECIDED"]
    assert world.provider.calls == []
    assert await world.sent_sms() == [
        render_held_sms(dropoff_code="D-1043"),
        render_rejected_sms(dropoff_code="D-1043"),
    ]


async def test_blurred_three_times_asks_twice_then_holds_at06() -> None:
    world = World(quality=FakeQualityGate(BLURRED))

    first = await world.submit()
    assert first["__interrupt__"][0].value["kind"] == "retake"
    assert await world.status() is DropoffStatus.RETAKE_REQUESTED

    second = await world.retake(1)
    assert second["__interrupt__"][0].value["kind"] == "retake"

    third = await world.retake(2)
    assert third["__interrupt__"][0].value["kind"] == "review"
    assert await world.status() is DropoffStatus.HELD
    assert (await world.record()).reasons == ("QUALITY_BLUR", "RETAKES_EXHAUSTED")
    assert [i.storage_key for i in world.quality.images] == ["mat_0.jpg", "mat_1.jpg", "mat_2.jpg"]
    assert world.detector.calls == 0

    # If a person still approves, the weight counts for nobody instead of disappearing.
    await world.review("approve")
    assert await world.status() is DropoffStatus.PAID
    shares = world.dropoffs.get_shares(world.dropoff_id)
    assert [(s.brand_id, str(s.kg)) for s in shares] == [(None, "2.000")]


async def test_good_retake_continues_to_payment() -> None:
    world = World(quality=FakeQualityGate(BLURRED, GOOD))
    await world.submit()
    await world.retake(1)
    assert await world.status() is DropoffStatus.PAID


async def test_inflated_weight_on_a_full_mat_is_held() -> None:
    world = World(typed_kg="2.0", all_items_on_mat=True)  # 72.5 g on the mat
    await world.submit()
    assert (await world.record()).reasons == ("WEIGHT_IMPLAUSIBLE",)


@pytest.mark.parametrize(
    ("broken", "reason"),
    [
        ({"detector": FakeDetector(error=RuntimeError("boom"))}, "MODEL_ERROR"),
        ({"detector": FakeDetector([])}, "QUALITY_TOO_FEW_ITEMS"),
        ({"integrity": FakeIntegrityChecker(error=RuntimeError("boom"))}, "CHECK_ERROR"),
        ({"weights": FakeWeightTableSource(WEIGHTS, error=RuntimeError("boom"))}, "CHECK_ERROR"),
    ],
)
async def test_anything_broken_holds_and_never_pays(broken: dict[str, Any], reason: str) -> None:
    world = World(**broken)
    await world.submit()
    assert await world.status() is DropoffStatus.HELD
    assert (await world.record()).reasons == (reason,)
    assert world.provider.calls == []


async def test_slow_model_counts_as_failed() -> None:
    class StuckDetector(FakeDetector):
        async def detect(self, image: ImageRef) -> Any:
            import asyncio

            await asyncio.sleep(5)

    world = World(detector=StuckDetector(), timeouts=NodeTimeouts(detect=0.01))
    await world.submit()
    assert (await world.record()).reasons == ("MODEL_ERROR",)


async def test_brand_model_failure_pays_the_collector_but_credits_no_brand() -> None:
    world = World(brands=FakeBrandRecognizer(error=RuntimeError("boom")))
    await world.submit()
    assert await world.status() is DropoffStatus.PAID
    assert {s.brand_id for s in world.dropoffs.get_shares(world.dropoff_id)} == {None}


async def test_payout_failure_is_queued_for_retry_without_sms_at08() -> None:
    world = World(provider=FakePayoutProvider(fail_next_n=1))
    await world.submit()
    assert await world.status() is DropoffStatus.PAYOUT_FAILED
    assert await world.outbox_topics() == [OutboxTopic.PAYOUT_RETRY]
    assert await world.events() == ["DROPOFF_ACCEPTED"]


async def test_payout_crash_is_also_queued_for_retry() -> None:
    class CrashingProvider(FakePayoutProvider):
        async def pay(self, req: Any) -> Any:
            raise ConnectionError("network down")

    world = World(provider=CrashingProvider())
    await world.submit()
    assert await world.status() is DropoffStatus.PAYOUT_FAILED
    assert await world.outbox_topics() == [OutboxTopic.PAYOUT_RETRY]


async def test_lost_commit_reply_does_not_repeat_the_ledger_entry_or_sms() -> None:
    """The database commits but the answer is lost, so the step runs again."""
    failures = iter([True])

    def flaky(uow: FakeUnitOfWork) -> FakeUnitOfWork:
        original = uow.commit

        async def commit() -> None:
            await original()
            if next(failures, False):
                # Keep the committed data, as PostgreSQL would.
                uow._dropoffs_snap = uow._ledger_snap = uow._outbox_snap = uow._payouts_snap = None
                raise ConnectionError("reply lost")

        uow.commit = commit  # type: ignore[method-assign]
        return uow

    world = World(integrity=_over_cap(), uow_wrapper=flaky)
    await world.submit()
    assert await world.events() == ["DROPOFF_HELD"]
    assert await world.outbox_topics() == [OutboxTopic.SMS_SEND]


async def test_checkpoints_hold_only_allowed_types_and_no_phone(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        world = World(integrity=_over_cap(), gps=GeoPoint(lat=23.75, lng=90.39))
        await world.submit()
        await world.review("approve")
        saved = (await world.agent.aget_state(world.config)).values
    assert saved["typed_kg"] == Kg(Decimal("2"))
    assert saved["gps"] == world.gps
    assert saved["review"].decision == "approve"
    assert saved["payout_status"] is PayoutStatus.SENT
    # Saved tuples come back as lists, so compare the contents.
    assert list(saved["shares"]) == world.dropoffs.get_shares(world.dropoff_id)
    assert "deserializ" not in caplog.text.lower()
    assert "01712" not in repr(saved)
