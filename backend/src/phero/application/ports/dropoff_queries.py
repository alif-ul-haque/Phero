"""CQRS-lite read-query port for drop-off evidence and admin overview (BE-07)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from phero.domain.values import (
    DropoffStatus,
    EprCategory,
    LedgerEventType,
    PayoutProviderKind,
    PayoutStatus,
    RewardType,
)


@dataclass(frozen=True, slots=True)
class ImageView:
    kind: str
    attempt: int
    storage_key: str
    sha256: str


@dataclass(frozen=True, slots=True)
class DetectionView:
    cls: str
    conf: float
    box: tuple[float, float, float, float]
    brand: str | None
    brand_conf: float | None
    brand_source: str


@dataclass(frozen=True, slots=True)
class ShareView:
    brand: str | None
    epr_category: EprCategory
    items: int
    share_pct: Decimal
    kg: Decimal


@dataclass(frozen=True, slots=True)
class CheckView:
    code: str
    result: str
    value: str | None
    threshold: str | None


@dataclass(frozen=True, slots=True)
class PayoutView:
    provider: PayoutProviderKind
    amount_bdt: Decimal
    ref: str | None
    status: PayoutStatus
    simulated: bool


@dataclass(frozen=True, slots=True)
class LedgerRefView:
    seq: int
    event: LedgerEventType
    prev_hash: str
    hash: str


@dataclass(frozen=True, slots=True)
class DropoffSummaryView:
    id: UUID
    code: str
    status: DropoffStatus
    typed_kg: Decimal
    reward: RewardType
    payout_bdt: Decimal | None
    commission_bdt: Decimal | None
    reasons: tuple[str, ...]
    shop_id: UUID
    shop_code: str
    shop_name: str
    collector_id: UUID
    collector_code: str
    collector_name: str
    collector_msisdn_masked: str
    received_at: datetime
    decided_at: datetime | None


@dataclass(frozen=True, slots=True)
class DropoffDetailView:
    id: UUID
    code: str
    status: DropoffStatus
    typed_kg: Decimal
    reward: RewardType
    all_items_on_mat: bool
    retakes: int
    gps_lat: float | None
    gps_lng: float | None
    gps_distance_m: float | None
    shop_id: UUID
    shop_code: str
    shop_name: str
    collector_id: UUID
    collector_code: str
    collector_name: str
    collector_msisdn_masked: str
    images: list[ImageView]
    detections: list[DetectionView]
    shares: list[ShareView]
    checks: list[CheckView]
    reasons: tuple[str, ...]
    decided_at: datetime | None
    payout: PayoutView | None
    commission_bdt: Decimal | None
    ledger: list[LedgerRefView]
    model_versions: dict[str, str]
    received_at: datetime


@dataclass(frozen=True, slots=True)
class AdminOverviewView:
    pending_shops: int
    held_reviews: int
    payout_failures: int
    verified_kg_today: Decimal
    latest_ledger: LedgerRefView | None


class DropoffQueryRepository(Protocol):
    """Read-only query port for drop-off evidence, filtered lists, and admin KPIs."""

    async def get_detail(self, dropoff_id: UUID) -> DropoffDetailView | None: ...

    async def list_summaries(
        self,
        *,
        shop_id: UUID | None,
        status: DropoffStatus | None,
        from_dt: datetime | None,
        to_dt: datetime | None,
        limit: int,
        offset: int,
    ) -> tuple[list[DropoffSummaryView], bool]: ...

    async def list_held_details(
        self,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[DropoffDetailView], bool]: ...

    async def get_admin_overview(self, *, today_start_utc: datetime) -> AdminOverviewView: ...
