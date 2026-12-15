"""Drop-off, evidence, review, and admin overview schemas (buildplan §7.3)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from phero.presentation.schemas.common import (
    BrandSource,
    CheckResult,
    DecimalStr,
    DetectorClass,
    DropoffStatus,
    EprCategory,
    ImageKind,
    LedgerEventType,
    PayoutProvider,
    PayoutStatus,
    ReasonCode,
    ReviewDecision,
    RewardType,
)


class DropoffAcceptedResponse(BaseModel):
    id: UUID
    code: str = Field(examples=["D-1043"])
    status: DropoffStatus = DropoffStatus.PROCESSING
    events_url: str = Field(
        examples=["/api/v1/dropoffs/7d0c5c1e-0000-4000-8000-000000001043/events"]
    )


class DropoffShopRef(BaseModel):
    id: UUID
    code: str = Field(examples=["S-014"])
    name: str = Field(examples=["Jamal Store"])


class DropoffCollectorRef(BaseModel):
    id: UUID
    code: str = Field(examples=["P-0217"])
    name: str = Field(examples=["Rokeya"])
    msisdn_masked: str = Field(examples=["01712-••4521"])


class DropoffImageItem(BaseModel):
    kind: ImageKind
    attempt: int = Field(ge=0, le=2)
    url: str
    sha256: str


class DetectionItem(BaseModel):
    cls: DetectorClass
    conf: float = Field(ge=0.0, le=1.0)
    box: tuple[float, float, float, float]
    brand: str | None = None
    brand_conf: float | None = Field(default=None, ge=0.0, le=1.0)
    brand_source: BrandSource = BrandSource.UNKNOWN


class BrandShareItem(BaseModel):
    brand: str | None = Field(default=None, description="Null represents unattributed weight.")
    epr_category: EprCategory
    items: int = Field(ge=0)
    share_pct: DecimalStr
    kg: DecimalStr


class IntegrityCheckItem(BaseModel):
    code: ReasonCode
    result: CheckResult
    value: Any = None
    threshold: Any = None


class DecisionInfo(BaseModel):
    status: DropoffStatus
    reasons: list[ReasonCode]
    decided_at: datetime | None = None


class PayoutInfo(BaseModel):
    provider: PayoutProvider
    amount_bdt: DecimalStr
    ref: str | None = None
    status: PayoutStatus
    simulated: bool = True


class LedgerRefItem(BaseModel):
    seq: int
    event: LedgerEventType
    prev_hash: str
    hash: str


class DropoffSummary(BaseModel):
    id: UUID
    code: str
    status: DropoffStatus
    typed_kg: DecimalStr
    reward: RewardType
    payout_bdt: DecimalStr | None = None
    commission_bdt: DecimalStr | None = None
    reasons: list[ReasonCode] = Field(default_factory=list)
    shop: DropoffShopRef
    collector: DropoffCollectorRef
    received_at: datetime
    decided_at: datetime | None = None


class DropoffListResponse(BaseModel):
    items: list[DropoffSummary]
    next_cursor: str | None = None


class DropoffDetailResponse(BaseModel):
    id: UUID
    code: str = Field(examples=["D-1043"])
    status: DropoffStatus
    typed_kg: DecimalStr
    reward: RewardType
    all_items_on_mat: bool = False
    retakes: int = Field(default=0, ge=0, le=2)
    gps_lat: float | None = None
    gps_lng: float | None = None
    gps_distance_m: float | None = None
    shop: DropoffShopRef
    collector: DropoffCollectorRef
    images: list[DropoffImageItem]
    detections: list[DetectionItem]
    shares: list[BrandShareItem]
    checks: list[IntegrityCheckItem]
    decision: DecisionInfo
    payout: PayoutInfo | None = None
    commission_bdt: DecimalStr | None = None
    ledger: list[LedgerRefItem]
    model_versions: dict[str, str]
    received_at: datetime


class ReviewQueueResponse(BaseModel):
    items: list[DropoffDetailResponse]
    next_cursor: str | None = None


class ReviewDecisionRequest(BaseModel):
    decision: ReviewDecision
    note: str = Field(min_length=1, max_length=500, examples=["Wet sachets, weight fine"])


class ReviewDecisionResponse(BaseModel):
    status: DropoffStatus = Field(examples=["approved"])


class AdminOverviewResponse(BaseModel):
    pending_shops: int = Field(ge=0)
    held_reviews: int = Field(ge=0)
    payout_failures: int = Field(ge=0)
    verified_kg_today: DecimalStr
    latest_ledger: LedgerRefItem | None = None
