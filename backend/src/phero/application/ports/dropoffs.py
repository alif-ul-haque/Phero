"""Drop-off repository port and application records (buildplan §3.7, §6.3)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

from phero.domain.values import DropoffStatus, EprCategory, Kg, RewardType, Taka


@dataclass(frozen=True, slots=True)
class DropoffImageRecord:
    """Stored mat or scale photo metadata linked to a drop-off."""

    id: UUID
    dropoff_id: UUID
    kind: str
    attempt: int
    storage_key: str
    sha256: str
    width: int | None = None
    height: int | None = None
    phash_masked: int | None = None


@dataclass(frozen=True, slots=True)
class DetectionRecord:
    """Single detected plastic item and optional brand classification on a mat image."""

    id: UUID
    image_id: UUID
    cls: str
    conf: float
    x1: float
    y1: float
    x2: float
    y2: float
    model_version: str
    brand_id: UUID | None = None
    sku_id: UUID | None = None
    brand_conf: float | None = None
    brand_source: str = "unknown"


@dataclass(frozen=True, slots=True)
class DetectionRecord:
    """One item found on a mat photo, with its box and recognised brand (FR-VER-04)."""

    cls: str
    conf: float
    box: tuple[float, float, float, float]
    brand_id: UUID | None
    brand_conf: float | None
    brand_source: str
    model_version: str


@dataclass(frozen=True, slots=True)
class BrandShareRecord:
    """Attributed (or unattributed when brand_id is None) kg share for a drop-off."""

    brand_id: UUID | None
    sku_id: UUID | None
    epr_category: EprCategory
    items: int
    share_pct: Decimal
    kg: Kg


@dataclass(frozen=True, slots=True)
class IntegrityCheckRecord:
    """Individual integrity check result persisted for auditability (FR-INT-09)."""

    code: str
    result: str
    value: Any = None
    threshold: Any = None
    detail: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class ReviewRecord:
    """Human-in-the-loop admin review decision on a held drop-off (FR-DEC-03)."""

    id: UUID
    dropoff_id: UUID
    reviewer_id: UUID
    decision: str
    note: str
    decided_at: datetime


@dataclass(frozen=True, slots=True)
class DropoffRecord:
    """Application-layer snapshot of a persisted drop-off."""

    id: UUID
    code: str
    shop_id: UUID
    collector_id: UUID
    typed_kg: Kg
    all_items_on_mat: bool
    reward: RewardType
    status: DropoffStatus
    idempotency_key: str
    received_at: datetime
    reasons: tuple[str, ...] = field(default_factory=tuple)
    decided_at: datetime | None = None
    payout_bdt: Taka | None = None
    commission_bdt: Taka | None = None
    retakes: int = 0
    gps_lat: float | None = None
    gps_lng: float | None = None
    gps_distance_m: float | None = None
    exif_taken_at: datetime | None = None
    captured_at: datetime | None = None
    agent_thread_id: str | None = None
    model_versions: dict[str, str] = field(default_factory=dict)


class DropoffRepository(Protocol):
    """Port for reading and persisting drop-offs and their verification evidence."""

    async def add(self, dropoff: DropoffRecord) -> DropoffRecord: ...

    async def add_images(
        self,
        dropoff_id: UUID,
        images: list[DropoffImageRecord],
    ) -> None: ...

    async def list_images(self, dropoff_id: UUID) -> list[DropoffImageRecord]: ...

    async def get(self, dropoff_id: UUID) -> DropoffRecord | None: ...

    async def get_by_idempotency_key(
        self,
        shop_id: UUID,
        idempotency_key: str,
    ) -> DropoffRecord | None: ...

    async def list_unfinished(self, *, limit: int = 20) -> list[UUID]:
        """Oldest drop-offs whose agent run should be working now, not waiting for a person."""
        ...

    async def next_code(self) -> str: ...

    async def mark_processing(self, dropoff_id: UUID) -> None:
        """Move a received drop-off to processing; any other status stays as it is."""
        ...

    async def update_decision(
        self,
        dropoff_id: UUID,
        *,
        status: DropoffStatus,
        reasons: tuple[str, ...],
        decided_at: datetime,
        payout_bdt: Taka | None = None,
        commission_bdt: Taka | None = None,
    ) -> DropoffRecord: ...

    async def save_shares(
        self,
        dropoff_id: UUID,
        shares: list[BrandShareRecord],
    ) -> None: ...

    async def save_checks(
        self,
        dropoff_id: UUID,
        checks: list[IntegrityCheckRecord],
    ) -> None: ...

    async def save_detections(
        self,
        image_id: UUID,
        detections: list[DetectionRecord],
    ) -> None:
        """Replace the items stored for one photo."""
        ...

    async def save_analysis(
        self,
        dropoff_id: UUID,
        *,
        expected_kg: Decimal | None,
        anomaly_score: float | None,
        model_versions: dict[str, str],
    ) -> None: ...

    async def save_review(self, review: ReviewRecord) -> ReviewRecord: ...

    async def find_review(self, dropoff_id: UUID) -> ReviewRecord | None: ...

    async def record_retake(
        self,
        dropoff_id: UUID,
        *,
        image: DropoffImageRecord,
        exif_taken_at: datetime | None = None,
    ) -> DropoffRecord: ...
