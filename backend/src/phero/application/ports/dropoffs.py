"""Drop-off repository port and application records (buildplan §3.7, §6.3)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

from phero.domain.values import DropoffStatus, EprCategory, Kg, RewardType, Taka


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
    model_versions: dict[str, str] = field(default_factory=dict)


class DropoffRepository(Protocol):
    """Port for reading and persisting drop-offs and their verification evidence."""

    async def add(self, dropoff: DropoffRecord) -> DropoffRecord: ...

    async def get(self, dropoff_id: UUID) -> DropoffRecord | None: ...

    async def get_by_idempotency_key(
        self,
        shop_id: UUID,
        idempotency_key: str,
    ) -> DropoffRecord | None: ...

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
