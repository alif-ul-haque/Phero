"""A complete drop-off world for agent tests: fake models and an in-memory database."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4, uuid5

from langgraph.types import Command

from phero.application.ports.dropoffs import DropoffImageRecord, DropoffRecord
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
from phero.domain.values import (
    DropoffStatus,
    EprCategory,
    GeoPoint,
    Kg,
    OutboxTopic,
    RewardType,
)
from phero.infrastructure.ai.agent.dropoff import (
    DropoffNodes,
    DropoffRules,
    NodeTimeouts,
    build_dropoff_agent,
)
from phero.infrastructure.ai.agent.executor import DropoffAgentExecutor
from phero.infrastructure.ai.agent.memory import in_memory_checkpointer
from tests.fakes.auth import DEMO_ADMIN_USER_ID, DEMO_SHOP_ID
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.ml import (
    FakeBrandRecognizer,
    FakeDetector,
    FakeIntegrityChecker,
    FakeQualityGate,
    FakeScaleReader,
    FakeWeightTableSource,
)
from tests.fakes.network import (
    DEMO_COLLECTOR_ID,
    FakeCollectorRepository,
    FakeShopRepository,
)
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.payout import FakePayoutProvider, FakePayoutRepository
from tests.fakes.pipeline import FakeAgentTelemetryRepository, FakeRunLock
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


def item(cls: DetectorClass) -> Detection:
    return Detection(cls=cls, conf=0.9, box=Box(0.1, 0.1, 0.2, 0.2))


def brand(brand_id: UUID | None) -> BrandPrediction:
    if brand_id is None:
        return BrandPrediction(None, 0.4, BrandSource.UNKNOWN)
    return BrandPrediction(brand_id, 0.95, BrandSource.CLASSIFIER)


def duplicate() -> FakeIntegrityChecker:
    check = CheckResult.raised(ReasonCode.DUP_EXACT)
    return FakeIntegrityChecker(IntegrityReport(checks=(check,)))


def over_cap() -> FakeIntegrityChecker:
    check = CheckResult.raised(ReasonCode.OVER_DAILY_CAP, value="25.000", threshold="15")
    return FakeIntegrityChecker(IntegrityReport(checks=(check,), anomaly_score=0.2))


MAT_ITEMS = [item(SACHET)] * 13 + [item(BOTTLE)] * 2


@dataclass
class World:
    """One drop-off, fake models and an in-memory database around the real agent.

    The mat shows 10 Sunsilk sachets (25 g), 2 Pran bottles (40 g) and 3 unknown sachets (7.5 g).
    """

    quality: FakeQualityGate = field(default_factory=lambda: FakeQualityGate(GOOD))
    detector: FakeDetector = field(default_factory=lambda: FakeDetector(MAT_ITEMS))
    brands: FakeBrandRecognizer = field(
        default_factory=lambda: FakeBrandRecognizer(
            [brand(SUNSILK)] * 10 + [brand(None)] * 3 + [brand(PRAN)] * 2
        )
    )
    integrity: FakeIntegrityChecker = field(default_factory=FakeIntegrityChecker)
    scale: FakeScaleReader | None = None  # Shows the typed weight unless a test says otherwise.
    weights: FakeWeightTableSource = field(default_factory=lambda: FakeWeightTableSource(WEIGHTS))
    provider: FakePayoutProvider = field(default_factory=FakePayoutProvider)
    timeouts: NodeTimeouts | None = None
    typed_kg: str = "2.0"
    all_items_on_mat: bool = False
    gps: GeoPoint | None = None
    exif_taken_at: datetime | None = None
    uow_wrapper: Callable[[FakeUnitOfWork], Any] = lambda uow: uow

    def __post_init__(self) -> None:
        self.dropoff_id = uuid4()
        self.dropoffs = FakeDropoffRepository()
        self.ledger = FakeLedgerRepository()
        self.waited = timedelta()
        self.outbox = FakeOutboxRepository(clock=lambda: datetime.now(UTC) + self.waited)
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
            scale_reader=self.scale or FakeScaleReader(f"{Decimal(self.typed_kg):.2f}"),
            uow_factory=self.uow,
            execute_payout=self.execute_payout,
            rules=DropoffRules(
                max_retakes=2,
                plausibility=PlausibilityLimits(Decimal("0.6"), Decimal("1.8"), Decimal("1.5")),
                unknown_share_warn=Decimal("0.60"),
                scale_tolerance=Decimal("0.05"),
            ),
            timeouts=self.timeouts,
        )
        self.nodes = nodes
        self.shops = FakeShopRepository.with_demo_shop()
        self.telemetry = FakeAgentTelemetryRepository()
        self.lock = FakeRunLock()
        self.memory = in_memory_checkpointer()
        self.agent = build_dropoff_agent(nodes, checkpointer=self.memory)

    def uow(self) -> Any:
        return self.uow_wrapper(
            FakeUnitOfWork(
                dropoffs=self.dropoffs,
                ledger=self.ledger,
                outbox=self.outbox,
                payouts=self.payouts,
            )
        )

    def executor(self) -> DropoffAgentExecutor:
        """What the API calls. A second one is like a restarted server with the same database."""

        @asynccontextmanager
        async def memory() -> AsyncIterator[Any]:
            yield self.memory

        return DropoffAgentExecutor(
            nodes=self.nodes,
            open_memory=memory,
            uow_factory=self.uow,
            shop_repo=self.shops,
            collector_repo=FakeCollectorRepository.with_demo_collector(),
            recorder=self.telemetry,
            lock=self.lock,
            lock_wait_s=1.0,
        )

    async def receive(self) -> datetime:
        """Store the drop-off and its photos, as the upload endpoint does."""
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
                status=DropoffStatus.RECEIVED,
                idempotency_key="idem-1",
                received_at=now,
                gps_lat=self.gps.lat if self.gps else None,
                gps_lng=self.gps.lng if self.gps else None,
                exif_taken_at=self.exif_taken_at,
            )
        )
        await self.dropoffs.add_images(
            self.dropoff_id, [self.photo("mat", 0, "a"), self.photo("scale", 0, "b")]
        )
        return now

    def photo(self, kind: str, attempt: int, sha: str) -> DropoffImageRecord:
        return DropoffImageRecord(
            id=uuid4(),
            dropoff_id=self.dropoff_id,
            kind=kind,
            attempt=attempt,
            storage_key=f"{kind}_{attempt}.jpg",
            sha256=sha * 64,
        )

    async def submit(self) -> dict[str, Any]:
        now = await self.receive()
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
                "exif_taken_at": self.exif_taken_at,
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
        return await self._run(Command(resume=await self.decide(decision)))

    async def decide(self, decision: str) -> dict[str, Any]:
        """Store the admin's decision only; the agent does not know about it yet."""
        outcome = await ReviewDropoff(uow_factory=self.uow).execute(
            dropoff_id=self.dropoff_id,
            reviewer_id=DEMO_ADMIN_USER_ID,
            decision=decision,
            note="Wet sachets, weight fine",
        )
        return outcome.resume_payload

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
        """Everything the agent queued, also a payment retry that starts after a short wait."""
        self.waited = timedelta(minutes=1)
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
