"""The steps of the drop-off agent. Each does one job and talks only to ports.

Safety rules followed here:
- If a model or check fails, the drop-off is held for a person. It is never paid by accident.
- `interrupt()` comes first in a pausing step, because that step re-runs from its top on resume.
- Every database write can run twice without creating a second ledger entry.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import structlog
from langgraph.types import interrupt

from phero.application.ports.dropoffs import (
    BrandShareRecord,
    DetectionRecord,
    IntegrityCheckRecord,
)
from phero.application.ports.ml import (
    BrandPrediction,
    BrandRecognizer,
    Detector,
    ImageRef,
    IntegrityChecker,
    IntegrityContext,
    QualityGate,
    QualityResult,
    ScaleReader,
    WeightTableSource,
)
from phero.application.ports.uow import UnitOfWork
from phero.application.use_cases.payouts import ExecutePayout
from phero.domain.errors import DomainError
from phero.domain.model.ledger import LedgerEvent
from phero.domain.model.verification import BrandSource, CheckResult
from phero.domain.reason_codes import ReasonCode
from phero.domain.services.attribution import (
    WeightShare,
    expected_kg,
    split_weight,
    unattributed_item_ratio,
)
from phero.domain.services.decision_policy import Decision, decide
from phero.domain.services.plausibility import PlausibilityLimits, check_plausibility
from phero.domain.services.scale import ScaleCheck, check_scale
from phero.domain.values import DropoffStatus, LedgerEventType, OutboxTopic, PayoutStatus
from phero.infrastructure.ai.agent.dropoff.state import DropoffState, ReviewInput
from phero.infrastructure.ai.utils.telemetry import NodeOutput

logger = structlog.get_logger(__name__)

_PAYOUT_RETRY_AFTER_S = 30


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class DropoffRules:
    """Business thresholds (SRS §7). Always passed in from settings, so there are no defaults."""

    max_retakes: int
    plausibility: PlausibilityLimits
    unknown_share_warn: Decimal
    scale_tolerance: Decimal


@dataclass(frozen=True, slots=True)
class NodeTimeouts:
    """Seconds a step may take before it counts as failed (buildplan §4.3)."""

    quality: float = 2.0
    detect: float = 5.0
    brands: float = 5.0
    scale: float = 3.0
    integrity: float = 3.0
    payout: float = 15.0


class DropoffNodes:
    """Holds the ports and rules; every public method is one step of the graph."""

    def __init__(
        self,
        *,
        quality_gate: QualityGate,
        detector: Detector,
        brand_recognizer: BrandRecognizer,
        weight_tables: WeightTableSource,
        integrity_checker: IntegrityChecker,
        scale_reader: ScaleReader,
        uow_factory: Callable[[], UnitOfWork],
        execute_payout: ExecutePayout,
        rules: DropoffRules,
        timeouts: NodeTimeouts | None = None,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._quality_gate = quality_gate
        self._detector = detector
        self._brand_recognizer = brand_recognizer
        self._weight_tables = weight_tables
        self._integrity_checker = integrity_checker
        self._scale_reader = scale_reader
        self._uow_factory = uow_factory
        self._execute_payout = execute_payout
        self.rules = rules
        self._timeouts = timeouts or NodeTimeouts()
        self._clock = clock

    # ------------------------------------------------------------------ photo quality, retakes

    async def quality_gate(self, state: DropoffState) -> NodeOutput:
        try:
            async with asyncio.timeout(self._timeouts.quality):
                quality = await self._quality_gate.assess(state["mat_image"])
        except Exception:
            # Treated as a bad photo: ask again, and after the last retake a person decides.
            _log_failure("quality_gate", state)
            quality = QualityResult(ok=False, codes=(ReasonCode.MODEL_ERROR,))
        return NodeOutput(
            update={"quality": quality},
            summary={
                "photo_ok": quality.ok,
                "codes": _values(quality.codes),
                "sharpness": quality.sharpness,
                "brightness": quality.brightness,
                "mat_found": quality.mat_found,
            },
            ok=ReasonCode.MODEL_ERROR not in quality.codes,
        )

    async def mark_retake(self, state: DropoffState) -> NodeOutput:
        codes = state["quality"].codes

        async def work(uow: UnitOfWork) -> None:
            await uow.dropoffs.update_decision(
                state["dropoff_id"],
                status=DropoffStatus.RETAKE_REQUESTED,
                reasons=_values(codes),
                decided_at=self._clock(),
            )

        await self._in_transaction(work)
        return NodeOutput(summary={"codes": _values(codes)})

    async def request_retake(self, state: DropoffState) -> NodeOutput:
        payload: dict[str, Any] = interrupt(
            {
                "kind": "retake",
                "dropoff_id": str(state["dropoff_id"]),
                "reasons": _values(state["quality"].codes),
            }
        )
        image = payload["mat_image"]
        taken_at = payload.get("exif_taken_at")
        update: dict[str, Any] = {
            "mat_image": ImageRef(storage_key=image["storage_key"], sha256=image["sha256"]),
            # Never keep the time of the old photo: the new one would look too old.
            "exif_taken_at": datetime.fromisoformat(taken_at) if taken_at else None,
            "retakes": state["retakes"] + 1,
        }
        return NodeOutput(update=update, summary={"retake": update["retakes"]})

    # ------------------------------------------------------------------ what is on the mat

    async def detect(self, state: DropoffState) -> NodeOutput:
        try:
            async with asyncio.timeout(self._timeouts.detect):
                result = await self._detector.detect(state["mat_image"])
        except Exception:
            _log_failure("detect", state)
            return NodeOutput(
                update={"detections": (), "checks": [CheckResult.raised(ReasonCode.MODEL_ERROR)]},
                summary={"items": 0},
                ok=False,
            )

        # An empty mat proves nothing, so a typed weight without any item goes to a person.
        found = len(result.items)
        items_check = (
            CheckResult.passed(ReasonCode.QUALITY_TOO_FEW_ITEMS, value=found, threshold=1)
            if found
            else CheckResult.raised(ReasonCode.QUALITY_TOO_FEW_ITEMS, value=0, threshold=1)
        )
        by_class = Counter(d.cls.value for d in result.items)
        return NodeOutput(
            update={
                "detections": result.items,
                "checks": [items_check],
                "model_versions": {"detector": result.model_version},
            },
            summary={"items": found, "by_class": dict(by_class)},
        )

    async def attribute_brands(self, state: DropoffState) -> NodeOutput:
        detections = state["detections"]
        unknown = BrandPrediction(brand_id=None, conf=0.0, source=BrandSource.UNKNOWN)
        predictions: tuple[BrandPrediction, ...] = (unknown,) * len(detections)
        versions: dict[str, str] = {}
        ok = True

        if detections:
            try:
                async with asyncio.timeout(self._timeouts.brands):
                    result = await self._brand_recognizer.recognize(state["mat_image"], detections)
                if len(result.predictions) != len(detections):
                    raise ValueError("The recogniser must return one prediction per item")
                predictions = result.predictions
                versions = {"brand": result.model_version}
            except Exception:
                # No brand is credited, but the collector's plastic is still real.
                _log_failure("attribute_brands", state)
                ok = False

        try:
            table = await self._weight_tables.load()
        except Exception:
            _log_failure("attribute_brands", state)
            shares = split_weight(state["typed_kg"], [])
            return NodeOutput(
                update={
                    "brand_predictions": predictions,
                    "shares": _share_records(shares),
                    "checks": [CheckResult.raised(ReasonCode.CHECK_ERROR)],
                    "model_versions": versions,
                },
                summary={"brands": 0},
                ok=False,
            )

        items = [
            table.item(d.cls, p.brand_id) for d, p in zip(detections, predictions, strict=True)
        ]
        ratio = unattributed_item_ratio(items).quantize(Decimal("0.01"))
        limit = self.rules.unknown_share_warn
        unknown_check = (
            CheckResult.raised(ReasonCode.UNKNOWN_SHARE_HIGH, value=ratio, threshold=limit)
            if ratio > limit
            else CheckResult.passed(ReasonCode.UNKNOWN_SHARE_HIGH, value=ratio, threshold=limit)
        )
        return NodeOutput(
            update={
                "brand_predictions": predictions,
                "shares": _share_records(split_weight(state["typed_kg"], items)),
                "expected_kg": expected_kg(items),
                "checks": [unknown_check],
                "model_versions": versions,
            },
            summary={
                "brands": len({i.brand_id for i in items if i.brand_id is not None}),
                "unknown_items": sum(1 for i in items if i.brand_id is None),
            },
            ok=ok,
        )

    # ------------------------------------------------------------------ checks and decision

    async def check_weight(self, state: DropoffState) -> NodeOutput:
        """Is the typed weight believable for these items, and does the scale show it too?"""
        scale, version = await self._read_scale(state)
        summary: dict[str, Any] = {
            "checked": False,
            "scale": scale.check.code.value if scale.check.is_raised else "ok",
        }
        update: dict[str, Any] = {"checks": [scale.check], "scale_kg": scale.scale_kg}
        if version is not None:
            update["model_versions"] = {"scale": version}

        expected = state.get("expected_kg")
        # Without items, the step that failed earlier already holds this drop-off.
        if expected is not None and state["detections"]:
            check = check_plausibility(
                state["typed_kg"],
                expected,
                all_items_on_mat=state["all_items_on_mat"],
                limits=self.rules.plausibility,
            )
            if check is not None:
                update["checks"].append(check)
                summary |= {"checked": True, "ratio": check.value, "result": check.outcome.value}
        return NodeOutput(update=update, summary=summary)

    async def _read_scale(self, state: DropoffState) -> tuple[ScaleCheck, str | None]:
        """A display that cannot be read only gives a warning (FR-VER-05)."""
        numbers: tuple[str, ...] = ()
        version = None
        image = state["scale_image"]
        if image is not None:
            try:
                async with asyncio.timeout(self._timeouts.scale):
                    reading = await self._scale_reader.read(image)
                numbers, version = reading.numbers, reading.model_version
            except Exception:
                _log_failure("read_scale", state)
        tolerance = self.rules.scale_tolerance
        return check_scale(state["typed_kg"], numbers, tolerance=tolerance), version

    async def check_integrity(self, state: DropoffState) -> NodeOutput:
        ctx = IntegrityContext(
            dropoff_id=state["dropoff_id"],
            shop_id=state["shop_id"],
            collector_id=state["collector_id"],
            typed_kg=state["typed_kg"],
            mat_image=state["mat_image"],
            scale_image=state["scale_image"],
            gps=state["gps"],
            received_at=state["received_at"],
            exif_taken_at=state["exif_taken_at"],
            items_on_mat=len(state["detections"]),
        )
        try:
            async with asyncio.timeout(self._timeouts.integrity):
                report = await self._integrity_checker.check(ctx)
        except Exception:
            _log_failure("check_integrity", state)
            return NodeOutput(
                update={"checks": [CheckResult.raised(ReasonCode.CHECK_ERROR)]},
                summary={"raised": [ReasonCode.CHECK_ERROR.value]},
                ok=False,
            )
        return NodeOutput(
            update={
                "checks": list(report.checks),
                "anomaly_score": report.anomaly_score,
                "photo_hash": report.photo_hash,
                "gps_distance_m": report.gps_distance_m,
            },
            summary={
                "checks": len(report.checks),
                "raised": [c.code.value for c in report.checks if c.is_raised],
            },
        )

    async def decide(self, state: DropoffState) -> NodeOutput:
        quality = state["quality"]
        outcome = decide(
            (c.code for c in state.get("checks", []) if c.is_raised),
            quality_ok=quality.ok,
            quality_failures=quality.codes,
            retakes=state["retakes"],
            max_retakes=self.rules.max_retakes,
        )
        update: dict[str, Any] = {"decision": outcome.decision, "reasons": outcome.reasons}
        if not quality.ok and outcome.decision is Decision.HOLD:
            update["checks"] = [
                *(CheckResult.raised(code) for code in quality.codes),
                CheckResult.raised(
                    ReasonCode.RETAKES_EXHAUSTED,
                    value=state["retakes"],
                    threshold=self.rules.max_retakes,
                ),
            ]
        return NodeOutput(
            update=update,
            summary={"decision": outcome.decision.value, "reasons": _values(outcome.reasons)},
        )

    # ------------------------------------------------------------------ human review

    async def mark_held(self, state: DropoffState) -> NodeOutput:
        async def work(uow: UnitOfWork) -> None:
            dropoff_id = state["dropoff_id"]
            if await uow.ledger.has_event(dropoff_id, LedgerEventType.DROPOFF_HELD):
                return
            await uow.dropoffs.save_shares(dropoff_id, _shares(state))
            await _save_evidence(uow, state)
            await uow.dropoffs.update_decision(
                dropoff_id,
                status=DropoffStatus.HELD,
                reasons=_values(state["reasons"]),
                decided_at=self._clock(),
            )
            await uow.ledger.append(_ledger_event(state, LedgerEventType.DROPOFF_HELD))
            await uow.outbox.enqueue(OutboxTopic.SMS_SEND, _sms(state, "held"))

        await self._in_transaction(work)
        return NodeOutput(summary={"reasons": _values(state["reasons"])})

    async def human_review(self, state: DropoffState) -> NodeOutput:
        payload: dict[str, Any] = interrupt(
            {
                "kind": "review",
                "dropoff_id": str(state["dropoff_id"]),
                "reasons": _values(state["reasons"]),
            }
        )
        decision = payload["decision"]
        if decision not in ("approve", "reject"):
            raise ValueError(f"Unknown review decision: {decision!r}")
        review = ReviewInput(decision=decision, reviewer_id=str(payload["reviewer_id"]))
        return NodeOutput(update={"review": review}, summary={"decision": decision})

    # ------------------------------------------------------------------ outcomes

    async def accept(self, state: DropoffState) -> NodeOutput:
        review = state.get("review")

        async def work(uow: UnitOfWork) -> None:
            dropoff_id = state["dropoff_id"]
            # Not the status: the review endpoint already set it to approved before resuming.
            if await uow.ledger.has_event(dropoff_id, LedgerEventType.DROPOFF_ACCEPTED):
                return
            if review is None:
                await uow.dropoffs.save_shares(dropoff_id, _shares(state))
                await _save_evidence(uow, state)
                await uow.dropoffs.update_decision(
                    dropoff_id,
                    status=DropoffStatus.APPROVED,
                    reasons=(),
                    decided_at=self._clock(),
                )
            else:
                await self._ensure_status(uow, state, DropoffStatus.APPROVED)
                await uow.ledger.append(_review_event(state, review))
            await uow.ledger.append(
                _ledger_event(state, LedgerEventType.DROPOFF_ACCEPTED, with_shares=True)
            )
            await uow.dropoffs.add_shop_bin_kg(state["shop_id"], state["typed_kg"])

        await self._in_transaction(work)
        return NodeOutput(summary={"typed_kg": str(state["typed_kg"])})

    async def payout(self, state: DropoffState) -> NodeOutput:
        dropoff_id = state["dropoff_id"]
        try:
            async with asyncio.timeout(self._timeouts.payout):
                record = await self._execute_payout.execute(dropoff_id)
            status = record.status
        except Exception as exc:
            # The provider may or may not have paid. The retry reuses the same idempotency key,
            # so it finds out without paying twice.
            logger.warning(
                "payout_step_failed", dropoff_id=str(dropoff_id), error=type(exc).__name__
            )
            await self._mark_payout_failed(state, retry=not isinstance(exc, DomainError))
            status = PayoutStatus.FAILED
        return NodeOutput(
            update={"payout_status": status},
            summary={"status": status.value},
            ok=status is not PayoutStatus.FAILED,
        )

    async def close_blocked(self, state: DropoffState) -> NodeOutput:
        async def work(uow: UnitOfWork) -> None:
            dropoff_id = state["dropoff_id"]
            if await uow.ledger.has_event(dropoff_id, LedgerEventType.DROPOFF_BLOCKED):
                return
            await _save_evidence(uow, state)
            await uow.dropoffs.update_decision(
                dropoff_id,
                status=DropoffStatus.BLOCKED,
                reasons=_values(state["reasons"]),
                decided_at=self._clock(),
            )
            await uow.ledger.append(_ledger_event(state, LedgerEventType.DROPOFF_BLOCKED))
            await uow.outbox.enqueue(OutboxTopic.SMS_SEND, _sms(state, "rejected"))

        await self._in_transaction(work)
        return NodeOutput(summary={"reasons": _values(state["reasons"])})

    async def close_rejected(self, state: DropoffState) -> NodeOutput:
        review = state["review"]
        assert review is not None, "close_rejected is only reachable after a review"

        async def work(uow: UnitOfWork) -> None:
            if await uow.ledger.has_event(state["dropoff_id"], LedgerEventType.REVIEW_DECIDED):
                return
            await self._ensure_status(uow, state, DropoffStatus.REJECTED)
            await uow.ledger.append(_review_event(state, review))
            await uow.outbox.enqueue(OutboxTopic.SMS_SEND, _sms(state, "rejected"))

        await self._in_transaction(work)
        return NodeOutput(summary={"reasons": _values(state["reasons"])})

    async def notify(self, state: DropoffState) -> NodeOutput:
        """Report whether the collector gets an SMS about this outcome.

        The SMS was queued in the same transaction as the payment, block or rejection, so it is
        never lost and never queued twice. After a failed payment it waits for the retry.
        """
        payout_status = state.get("payout_status")
        return NodeOutput(summary={"sms_queued": payout_status in (None, PayoutStatus.SENT)})

    # ------------------------------------------------------------------ helpers

    async def _in_transaction(self, work: Callable[[UnitOfWork], Awaitable[None]]) -> None:
        """Run `work` in one transaction and retry once if the database hiccups."""
        for attempt in (1, 2):
            try:
                async with self._uow_factory() as uow:
                    await work(uow)
                    await uow.commit()
                return
            except DomainError:
                raise
            except Exception as exc:
                if attempt == 2:
                    raise
                logger.warning("transaction_retried", error=type(exc).__name__)

    async def _ensure_status(
        self, uow: UnitOfWork, state: DropoffState, status: DropoffStatus
    ) -> None:
        record = await uow.dropoffs.get(state["dropoff_id"])
        if record is None or record.status is not status:
            await uow.dropoffs.update_decision(
                state["dropoff_id"],
                status=status,
                reasons=_values(state["reasons"]),
                decided_at=self._clock(),
            )

    async def _mark_payout_failed(self, state: DropoffState, *, retry: bool) -> None:
        async def work(uow: UnitOfWork) -> None:
            record = await uow.dropoffs.get(state["dropoff_id"])
            if record is None or record.status is not DropoffStatus.APPROVED:
                return
            await uow.dropoffs.update_decision(
                record.id,
                status=DropoffStatus.PAYOUT_FAILED,
                reasons=record.reasons,
                decided_at=record.decided_at or self._clock(),
            )
            if retry:
                await uow.outbox.enqueue(
                    OutboxTopic.PAYOUT_RETRY,
                    {
                        "dropoff_id": str(record.id),
                        "attempt": 1,
                        "retry_after_s": _PAYOUT_RETRY_AFTER_S,
                    },
                    delay_s=_PAYOUT_RETRY_AFTER_S,
                )

        await self._in_transaction(work)


def _log_failure(node: str, state: DropoffState) -> None:
    logger.warning(
        "agent_step_failed", node=node, dropoff_id=str(state["dropoff_id"]), exc_info=True
    )


def _values(codes: Iterable[ReasonCode]) -> tuple[str, ...]:
    return tuple(code.value for code in codes)


def _share_records(shares: Iterable[WeightShare]) -> tuple[BrandShareRecord, ...]:
    return tuple(
        BrandShareRecord(
            brand_id=s.brand_id,
            sku_id=s.sku_id,
            epr_category=s.epr_category,
            items=s.items,
            share_pct=s.share_pct,
            kg=s.kg,
        )
        for s in shares
    )


def _shares(state: DropoffState) -> list[BrandShareRecord]:
    """Shares found so far; without any, the whole weight stays unattributed, never lost."""
    found = state.get("shares")
    return list(found or _share_records(split_weight(state["typed_kg"], [])))


async def _save_evidence(uow: UnitOfWork, state: DropoffState) -> None:
    """Store what the agent saw, so an admin can check every decision (FR-DEC-03)."""
    dropoff_id = state["dropoff_id"]
    await uow.dropoffs.save_checks(dropoff_id, _check_records(state))
    await uow.dropoffs.save_analysis(
        dropoff_id,
        expected_kg=state.get("expected_kg"),
        anomaly_score=state.get("anomaly_score"),
        gps_distance_m=state.get("gps_distance_m"),
        scale_kg=state.get("scale_kg"),
        model_versions=state.get("model_versions", {}),
    )
    images = await uow.dropoffs.list_images(dropoff_id)
    image = next((i for i in images if i.storage_key == state["mat_image"].storage_key), None)
    if image is None:
        return
    photo_hash = state.get("photo_hash")
    if photo_hash is not None:
        await uow.dropoffs.update_image_phash(image.id, photo_hash)
    detections = state.get("detections", ())
    if not detections:
        return
    version = state["model_versions"]["detector"]
    await uow.dropoffs.save_detections(
        image.id,
        [
            DetectionRecord(
                cls=d.cls.value,
                conf=d.conf,
                box=(d.box.x1, d.box.y1, d.box.x2, d.box.y2),
                brand_id=p.brand_id,
                brand_conf=p.conf,
                brand_source=p.source.value,
                model_version=version,
            )
            for d, p in zip(detections, state["brand_predictions"], strict=True)
        ],
    )


def _check_records(state: DropoffState) -> list[IntegrityCheckRecord]:
    return [
        IntegrityCheckRecord(
            code=c.code.value,
            result=c.outcome.value,
            value=c.value,
            threshold=c.threshold,
            detail={"matches": c.matches} if c.matches else None,
        )
        for c in state.get("checks", [])
    ]


def _sms(state: DropoffState, kind: str) -> dict[str, Any]:
    """Job for the outbox worker, which looks up the phone number and renders the Bangla text."""
    return {
        "kind": kind,
        "idempotency_key": f"sms:{kind}:{state['dropoff_id']}",
        "dropoff_id": str(state["dropoff_id"]),
        "dropoff_code": state["dropoff_code"],
        "collector_id": str(state["collector_id"]),
    }


def _ledger_event(
    state: DropoffState, event_type: LedgerEventType, *, with_shares: bool = False
) -> LedgerEvent:
    """Ledger entry with codes only: no names and no phone numbers (FR-LED-05)."""
    payload: dict[str, Any] = {
        "dropoff_code": state["dropoff_code"],
        "shop_code": state["shop_code"],
        "collector_code": state["collector_code"],
        "typed_kg": str(state["typed_kg"]),
        "reasons": list(_values(state["reasons"])),
        "model_versions": state.get("model_versions", {}),
    }
    if with_shares:
        payload["shares"] = [
            {
                "brand_id": _optional_id(s.brand_id),
                "epr_category": s.epr_category.value,
                "items": s.items,
                "kg": str(s.kg),
            }
            for s in _shares(state)
        ]
    images = [state["mat_image"].sha256]
    scale_image = state["scale_image"]
    if scale_image is not None:
        images.append(scale_image.sha256)
    return LedgerEvent(
        event_type=event_type,
        entity_type="dropoff",
        entity_id=state["dropoff_id"],
        payload=payload,
        image_sha256=tuple(images),
    )


def _review_event(state: DropoffState, review: ReviewInput) -> LedgerEvent:
    return LedgerEvent(
        event_type=LedgerEventType.REVIEW_DECIDED,
        entity_type="dropoff",
        entity_id=state["dropoff_id"],
        payload={
            "dropoff_code": state["dropoff_code"],
            "decision": review.decision,
            "reviewer_id": review.reviewer_id,
            "reasons": list(_values(state["reasons"])),
        },
    )


def _optional_id(value: UUID | None) -> str | None:
    return None if value is None else str(value)
