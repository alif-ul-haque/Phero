"""Shop, collector, and company repository ports (FR-SHOP, BE-04)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol
from uuid import UUID

from phero.domain.values import CompanyKind, Kg, Phone, RewardType, ShopStatus, Taka


@dataclass(frozen=True, slots=True)
class ShopRecord:
    """Application-level partner shop record."""

    id: UUID
    code: str
    owner_user_id: UUID | None
    name: str
    owner_name: str
    phone: str
    thana: str
    address: str
    lat: float
    lng: float
    status: ShopStatus
    bin_capacity_kg: Kg
    bin_current_kg: Kg
    commission_bdt_per_kg: Taka
    applied_at: datetime
    approved_at: datetime | None = None
    approved_by: UUID | None = None

    @property
    def bin_fill_pct(self) -> Decimal:
        if self.bin_capacity_kg.value <= Decimal("0"):
            return Decimal("0.0")
        pct = (self.bin_current_kg.value / self.bin_capacity_kg.value) * Decimal("100")
        return pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class CollectorRecord:
    """Application-level collector (picker/household) record."""

    id: UUID
    code: str
    phone: Phone
    name: str
    payout_msisdn: Phone
    reward_pref: RewardType
    registered_shop_id: UUID
    daily_cap_kg: Kg
    consent_at: datetime | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class CompanyRecord:
    """Application-level brand/producer/importer/PRO tenant record."""

    id: UUID
    name: str
    kind: CompanyKind
    created_at: datetime


class ShopRepository(Protocol):
    """Port for partner shop applications, lookup, and approval decisions."""

    async def add(self, shop: ShopRecord) -> ShopRecord: ...

    async def get(self, shop_id: UUID) -> ShopRecord | None: ...

    async def get_by_owner(self, owner_user_id: UUID) -> ShopRecord | None: ...

    async def list_by_status(
        self,
        *,
        status: ShopStatus | None = None,
        limit: int = 20,
    ) -> list[ShopRecord]: ...

    async def update_status(
        self,
        shop_id: UUID,
        *,
        status: ShopStatus,
        approved_at: datetime | None,
        approved_by: UUID | None,
    ) -> ShopRecord: ...

    async def next_code(self) -> str: ...


class CollectorRepository(Protocol):
    """Port for collector phone lookup and registration."""

    async def add(self, collector: CollectorRecord) -> CollectorRecord: ...

    async def get(self, collector_id: UUID) -> CollectorRecord | None: ...

    async def find_by_phone(self, phone: Phone) -> CollectorRecord | None: ...

    async def list_recent(self, *, limit: int = 50) -> list[CollectorRecord]: ...

    async def next_code(self) -> str: ...


class CompanyRepository(Protocol):
    """Port for producer/brand/PRO tenant provisioning."""

    async def add_company(self, company: CompanyRecord) -> CompanyRecord: ...

    async def get_company(self, company_id: UUID) -> CompanyRecord | None: ...
