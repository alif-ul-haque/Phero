"""Brand EPR progress, monthly trend, partner shop, and SKU breakdown use cases (BE-12)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from phero.application.ports.auth import Principal
from phero.application.ports.brand_queries import (
    BrandQueryRepository,
    MonthlyTrendRow,
    PartnerShopRow,
    ThanaBreakdownRow,
)
from phero.domain.errors import ForbiddenError, NotFoundError, ValidationError
from phero.domain.services.epr_progress import (
    CANONICAL_EPR_CATEGORIES,
    CategoryProgressMetrics,
    compute_category_progress,
    default_epr_targets,
    destination_for_pack_type,
)
from phero.domain.values import DestinationKind, EprCategory, PackType, UserRole

_KG_QUANT = Decimal("0.001")


def _utc_now() -> datetime:
    return datetime.now(UTC)


def resolve_brand_company_id(
    principal: Principal,
    requested_company_id: UUID | None = None,
) -> UUID:
    """Resolve and strictly authorize the target company_id (FR-AUTH-04, AT-11)."""
    if principal.role == UserRole.BRAND:
        if principal.company_id is None:
            raise ForbiddenError("Brand account is not linked to any company.")
        if requested_company_id is not None and requested_company_id != principal.company_id:
            raise NotFoundError("Company not found.")
        return principal.company_id
    if principal.role == UserRole.ADMIN:
        if requested_company_id is None:
            raise ValidationError(
                "Query parameter 'company_id' is required for admin requests.",
                code="COMPANY_ID_REQUIRED",
            )
        return requested_company_id
    raise ForbiddenError("Only brand or admin accounts can access EPR progress.")


@dataclass(frozen=True, slots=True)
class BrandProgressResult:
    """Computed brand EPR progress across all 5 categories plus thana breakdown."""

    company_id: UUID
    company_name: str
    epr_year: int
    categories: list[CategoryProgressMetrics]
    unattributed_kg: Decimal
    thanas: list[ThanaBreakdownRow]
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class SkuBreakdownResult:
    """SKU attribution row enriched with end-of-life destination kind (FR-PICK-03)."""

    sku_id: UUID
    brand: str
    name: str
    pack_type: PackType
    epr_category: EprCategory
    items: int
    kg: Decimal
    destination_kind: DestinationKind


class GetBrandProgress:
    """Compute verified EPR progress for all 5 categories, unattributed kg, and thanas."""

    def __init__(
        self,
        *,
        brand_query_repo: BrandQueryRepository,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._repo = brand_query_repo
        self._clock = clock

    async def execute_for_company(
        self,
        company_id: UUID,
        *,
        year: int = 1,
    ) -> BrandProgressResult:
        company_name = await self._repo.get_company_name(company_id)
        if company_name is None:
            raise NotFoundError("Company not found.")

        obligations = {
            row.category: row for row in await self._repo.list_obligations(company_id, year)
        }
        collected_by_cat = {
            row.category: row.collected_kg
            for row in await self._repo.list_collected_by_category(company_id)
        }
        default_collect_pct, default_recycle_pct = default_epr_targets(year)

        categories: list[CategoryProgressMetrics] = []
        for cat in CANONICAL_EPR_CATEGORIES:
            ob = obligations.get(cat)
            placed_kg = ob.placed_on_market_kg if ob is not None else Decimal("0.000")
            collect_pct = ob.collect_target_pct if ob is not None else default_collect_pct
            recycle_pct = ob.recycle_target_pct if ob is not None else default_recycle_pct
            collected_kg = collected_by_cat.get(cat, Decimal("0.000"))
            categories.append(
                compute_category_progress(
                    cat,
                    placed_on_market_kg=placed_kg,
                    collect_target_pct=collect_pct,
                    recycle_target_pct=recycle_pct,
                    collected_kg=collected_kg,
                )
            )

        unattributed = (await self._repo.get_unattributed_kg()).quantize(
            _KG_QUANT, rounding=ROUND_HALF_UP
        )
        thanas = await self._repo.list_thana_breakdown(company_id)

        return BrandProgressResult(
            company_id=company_id,
            company_name=company_name,
            epr_year=year,
            categories=categories,
            unattributed_kg=unattributed,
            thanas=thanas,
            updated_at=self._clock(),
        )

    async def execute(
        self,
        principal: Principal,
        *,
        year: int = 1,
        company_id: UUID | None = None,
    ) -> BrandProgressResult:
        resolved_company_id = resolve_brand_company_id(principal, company_id)
        return await self.execute_for_company(resolved_company_id, year=year)


class GetBrandTrend:
    """Fetch chronological monthly verified kg totals for a company's brands."""

    def __init__(
        self,
        *,
        brand_query_repo: BrandQueryRepository,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._repo = brand_query_repo
        self._clock = clock

    async def execute(
        self,
        principal: Principal,
        *,
        months: int = 6,
        company_id: UUID | None = None,
    ) -> list[MonthlyTrendRow]:
        resolved_company_id = resolve_brand_company_id(principal, company_id)
        if await self._repo.get_company_name(resolved_company_id) is None:
            raise NotFoundError("Company not found.")
        return await self._repo.list_monthly_trend(
            resolved_company_id,
            months=months,
            now_utc=self._clock(),
        )


class GetBrandShops:
    """Fetch partner shop locations and verified volumes for a company's brands."""

    def __init__(self, *, brand_query_repo: BrandQueryRepository) -> None:
        self._repo = brand_query_repo

    async def execute(
        self,
        principal: Principal,
        *,
        company_id: UUID | None = None,
    ) -> list[PartnerShopRow]:
        resolved_company_id = resolve_brand_company_id(principal, company_id)
        if await self._repo.get_company_name(resolved_company_id) is None:
            raise NotFoundError("Company not found.")
        return await self._repo.list_partner_shops(resolved_company_id)


class GetBrandSkus:
    """Fetch SKU-level verified volumes enriched with EoL destination kind."""

    def __init__(self, *, brand_query_repo: BrandQueryRepository) -> None:
        self._repo = brand_query_repo

    async def execute(
        self,
        principal: Principal,
        *,
        company_id: UUID | None = None,
    ) -> list[SkuBreakdownResult]:
        resolved_company_id = resolve_brand_company_id(principal, company_id)
        if await self._repo.get_company_name(resolved_company_id) is None:
            raise NotFoundError("Company not found.")
        rows = await self._repo.list_sku_breakdown(resolved_company_id)
        return [
            SkuBreakdownResult(
                sku_id=row.sku_id,
                brand=row.brand,
                name=row.name,
                pack_type=row.pack_type,
                epr_category=row.epr_category,
                items=row.items,
                kg=row.kg.quantize(_KG_QUANT, rounding=ROUND_HALF_UP),
                destination_kind=destination_for_pack_type(row.pack_type),
            )
            for row in rows
        ]
