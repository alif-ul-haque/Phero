"""Read-query port for brand EPR progress, trends, partner shops, and SKUs (BE-12)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from phero.application.ports.dropoff_queries import DropoffSummaryView
from phero.domain.values import EprCategory, PackType


@dataclass(frozen=True, slots=True)
class ObligationRow:
    """Persisted EPR obligation row for a company, year, and category."""

    category: EprCategory
    placed_on_market_kg: Decimal
    collect_target_pct: Decimal
    recycle_target_pct: Decimal


@dataclass(frozen=True, slots=True)
class CategoryCollectedRow:
    """Verified collected kg aggregated per EPR category for a company's brands."""

    category: EprCategory
    collected_kg: Decimal


@dataclass(frozen=True, slots=True)
class ThanaBreakdownRow:
    """Verified collected kg and drop-off count per Dhaka thana."""

    thana: str
    collected_kg: Decimal
    dropoffs_count: int


@dataclass(frozen=True, slots=True)
class MonthlyTrendRow:
    """Verified collected kg and drop-off count for one YYYY-MM month (Asia/Dhaka)."""

    month: str
    collected_kg: Decimal
    dropoffs_count: int


@dataclass(frozen=True, slots=True)
class PartnerShopRow:
    """Partner shop location and verified volume for a company's brands."""

    id: UUID
    code: str
    name: str
    thana: str
    lat: float
    lng: float
    collected_kg: Decimal
    dropoffs_count: int


@dataclass(frozen=True, slots=True)
class SkuBreakdownRow:
    """SKU-level verified item counts and kg for a company's brands."""

    sku_id: UUID
    brand: str
    name: str
    pack_type: PackType
    epr_category: EprCategory
    items: int
    kg: Decimal


@dataclass(frozen=True, slots=True)
class BrandLedgerRefRow:
    """Verified ledger entry linked to a company's attributed drop-off (FR-EPR-04, AT-09)."""

    seq: int
    event_type: str
    dropoff_id: UUID
    dropoff_code: str
    hash: str
    created_at: datetime


class BrandQueryRepository(Protocol):
    """Read-only SQL queries backing brand EPR progress, reports (BE-13), and audit (BE-14)."""

    async def get_company_name(self, company_id: UUID) -> str | None: ...

    async def list_obligations(self, company_id: UUID, epr_year: int) -> list[ObligationRow]: ...

    async def list_collected_by_category(self, company_id: UUID) -> list[CategoryCollectedRow]: ...

    async def get_unattributed_kg(self) -> Decimal: ...

    async def list_thana_breakdown(self, company_id: UUID) -> list[ThanaBreakdownRow]: ...

    async def list_monthly_trend(
        self,
        company_id: UUID,
        *,
        months: int,
        now_utc: datetime,
    ) -> list[MonthlyTrendRow]: ...

    async def list_partner_shops(self, company_id: UUID) -> list[PartnerShopRow]: ...

    async def list_sku_breakdown(self, company_id: UUID) -> list[SkuBreakdownRow]: ...

    async def list_ledger_refs(
        self,
        company_id: UUID,
        *,
        limit: int = 100,
    ) -> list[BrandLedgerRefRow]: ...

    async def list_verified_batches(
        self,
        company_id: UUID,
        *,
        limit: int = 50,
    ) -> list[DropoffSummaryView]: ...

    async def is_verified_dropoff_for_company(
        self,
        company_id: UUID,
        dropoff_id: UUID,
    ) -> bool: ...
