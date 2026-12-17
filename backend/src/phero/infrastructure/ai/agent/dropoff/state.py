"""Shared state of one drop-off run; it is saved as a checkpoint after every step."""

from __future__ import annotations

import operator
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, TypedDict
from uuid import UUID

from phero.application.ports.dropoffs import BrandShareRecord
from phero.application.ports.ml import BrandPrediction, Detection, ImageRef, QualityResult
from phero.domain.model.verification import CheckResult
from phero.domain.reason_codes import ReasonCode
from phero.domain.services.decision_policy import Decision
from phero.domain.values import GeoPoint, Kg, PayoutStatus
from phero.infrastructure.ai.utils.telemetry import StepLog


@dataclass(frozen=True, slots=True)
class ReviewInput:
    """Admin decision delivered when a held drop-off resumes. The note stays in `reviews`."""

    decision: Literal["approve", "reject"]
    reviewer_id: str


class DropoffInput(TypedDict):
    """What must be known before the first step runs."""

    dropoff_id: UUID
    dropoff_code: str
    shop_id: UUID
    shop_code: str
    collector_id: UUID
    collector_code: str
    typed_kg: Kg
    all_items_on_mat: bool
    mat_image: ImageRef
    scale_image: ImageRef | None
    gps: GeoPoint | None
    received_at: datetime
    exif_taken_at: datetime | None
    retakes: int


class DropoffState(DropoffInput, total=False):
    """Input plus what each step adds. Holds no photo bytes and no phone numbers."""

    quality: QualityResult
    detections: tuple[Detection, ...]
    brand_predictions: tuple[BrandPrediction, ...]
    shares: tuple[BrandShareRecord, ...]
    expected_kg: Decimal
    scale_kg: Decimal | None
    anomaly_score: float | None
    photo_hash: int | None
    gps_distance_m: float | None
    # Steps add to these lists; a step never replaces what an earlier one found.
    checks: Annotated[list[CheckResult], operator.add]
    steps: Annotated[list[StepLog], operator.add]
    model_versions: Annotated[dict[str, str], operator.or_]
    decision: Decision
    reasons: tuple[ReasonCode, ...]
    review: ReviewInput | None
    payout_status: PayoutStatus
