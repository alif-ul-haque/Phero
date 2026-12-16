"""SQLAlchemy 2.0 implementation of BrandQueryRepository (BE-12, FR-EPR-01..03)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.brand_queries import (
    BrandLedgerRefRow,
    CategoryCollectedRow,
    MonthlyTrendRow,
    ObligationRow,
    PartnerShopRow,
    SkuBreakdownRow,
    ThanaBreakdownRow,
)
from phero.domain.values import DropoffStatus, EprCategory, PackType
from phero.infrastructure.db.orm import (
    BrandOrm,
    CompanyOrm,
    DropoffOrm,
    DropoffShareOrm,
    EprObligationOrm,
    LedgerEntryOrm,
    ShopOrm,
    SkuOrm,
)

_DHAKA_TZ = timezone(timedelta(hours=6))
_KG_QUANT = Decimal("0.001")
_VERIFIED_STATUSES = (DropoffStatus.APPROVED.value, DropoffStatus.PAID.value)


def _to_kg(value: object) -> Decimal:
    raw = value if isinstance(value, Decimal) else Decimal(str(value))
    return raw.quantize(_KG_QUANT, rounding=ROUND_HALF_UP)


def _month_window_start_utc(now_utc: datetime, months: int) -> datetime:
    now_dhaka = now_utc.astimezone(_DHAKA_TZ)
    total_months = now_dhaka.year * 12 + (now_dhaka.month - 1) - max(0, months - 1)
    start_year, start_month_zero = divmod(total_months, 12)
    start_dhaka = datetime(start_year, start_month_zero + 1, 1, 0, 0, 0, tzinfo=_DHAKA_TZ)
    return start_dhaka.astimezone(UTC)


class SqlAlchemyBrandQueryRepository:
    """Read-only PostgreSQL queries strictly counting approved/paid drop-offs (FR-EPR-03)."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def get_company_name(self, company_id: UUID) -> str | None:
        async with self._session_factory() as session:
            stmt = select(CompanyOrm.name).where(CompanyOrm.id == company_id)
            return (await session.execute(stmt)).scalar_one_or_none()

    async def list_obligations(self, company_id: UUID, epr_year: int) -> list[ObligationRow]:
        async with self._session_factory() as session:
            stmt = select(EprObligationOrm).where(
                EprObligationOrm.company_id == company_id,
                EprObligationOrm.epr_year == epr_year,
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [
                ObligationRow(
                    category=EprCategory(row.category),
                    placed_on_market_kg=row.placed_on_market_kg,
                    collect_target_pct=row.collect_target_pct,
                    recycle_target_pct=row.recycle_target_pct,
                )
                for row in rows
            ]

    async def list_collected_by_category(self, company_id: UUID) -> list[CategoryCollectedRow]:
        async with self._session_factory() as session:
            stmt = (
                select(
                    DropoffShareOrm.epr_category,
                    func.coalesce(func.sum(DropoffShareOrm.kg), Decimal("0.000")),
                )
                .join(DropoffOrm, DropoffOrm.id == DropoffShareOrm.dropoff_id)
                .join(BrandOrm, BrandOrm.id == DropoffShareOrm.brand_id)
                .where(
                    BrandOrm.company_id == company_id,
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                )
                .group_by(DropoffShareOrm.epr_category)
            )
            rows = (await session.execute(stmt)).all()
            return [
                CategoryCollectedRow(category=EprCategory(cat), collected_kg=_to_kg(total))
                for cat, total in rows
            ]

    async def get_unattributed_kg(self) -> Decimal:
        async with self._session_factory() as session:
            stmt = (
                select(func.coalesce(func.sum(DropoffShareOrm.kg), Decimal("0.000")))
                .join(DropoffOrm, DropoffOrm.id == DropoffShareOrm.dropoff_id)
                .where(
                    DropoffShareOrm.brand_id.is_(None),
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                )
            )
            total = (await session.execute(stmt)).scalar_one()
            return _to_kg(total)

    async def list_thana_breakdown(self, company_id: UUID) -> list[ThanaBreakdownRow]:
        async with self._session_factory() as session:
            kg_sum = func.coalesce(func.sum(DropoffShareOrm.kg), Decimal("0.000"))
            stmt = (
                select(
                    ShopOrm.thana,
                    kg_sum,
                    func.count(func.distinct(DropoffOrm.id)),
                )
                .join(DropoffOrm, DropoffOrm.id == DropoffShareOrm.dropoff_id)
                .join(BrandOrm, BrandOrm.id == DropoffShareOrm.brand_id)
                .join(ShopOrm, ShopOrm.id == DropoffOrm.shop_id)
                .where(
                    BrandOrm.company_id == company_id,
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                )
                .group_by(ShopOrm.thana)
                .order_by(kg_sum.desc(), ShopOrm.thana.asc())
            )
            rows = (await session.execute(stmt)).all()
            return [
                ThanaBreakdownRow(
                    thana=thana,
                    collected_kg=_to_kg(total),
                    dropoffs_count=int(count),
                )
                for thana, total, count in rows
            ]

    async def list_monthly_trend(
        self,
        company_id: UUID,
        *,
        months: int,
        now_utc: datetime,
    ) -> list[MonthlyTrendRow]:
        cutoff_utc = _month_window_start_utc(now_utc, months)
        ts_expr = func.coalesce(DropoffOrm.decided_at, DropoffOrm.received_at)
        month_expr = func.to_char(func.timezone("Asia/Dhaka", ts_expr), "YYYY-MM")
        async with self._session_factory() as session:
            stmt = (
                select(
                    month_expr,
                    func.coalesce(func.sum(DropoffShareOrm.kg), Decimal("0.000")),
                    func.count(func.distinct(DropoffOrm.id)),
                )
                .join(DropoffOrm, DropoffOrm.id == DropoffShareOrm.dropoff_id)
                .join(BrandOrm, BrandOrm.id == DropoffShareOrm.brand_id)
                .where(
                    BrandOrm.company_id == company_id,
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                    ts_expr >= cutoff_utc,
                )
                .group_by(month_expr)
                .order_by(month_expr.asc())
            )
            rows = (await session.execute(stmt)).all()
            return [
                MonthlyTrendRow(
                    month=str(month),
                    collected_kg=_to_kg(total),
                    dropoffs_count=int(count),
                )
                for month, total, count in rows
            ]

    async def list_partner_shops(self, company_id: UUID) -> list[PartnerShopRow]:
        async with self._session_factory() as session:
            kg_sum = func.coalesce(func.sum(DropoffShareOrm.kg), Decimal("0.000"))
            stmt = (
                select(
                    ShopOrm.id,
                    ShopOrm.code,
                    ShopOrm.name,
                    ShopOrm.thana,
                    ShopOrm.lat,
                    ShopOrm.lng,
                    kg_sum,
                    func.count(func.distinct(DropoffOrm.id)),
                )
                .join(DropoffOrm, DropoffOrm.id == DropoffShareOrm.dropoff_id)
                .join(BrandOrm, BrandOrm.id == DropoffShareOrm.brand_id)
                .join(ShopOrm, ShopOrm.id == DropoffOrm.shop_id)
                .where(
                    BrandOrm.company_id == company_id,
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                )
                .group_by(
                    ShopOrm.id,
                    ShopOrm.code,
                    ShopOrm.name,
                    ShopOrm.thana,
                    ShopOrm.lat,
                    ShopOrm.lng,
                )
                .order_by(kg_sum.desc(), ShopOrm.code.asc())
            )
            rows = (await session.execute(stmt)).all()
            return [
                PartnerShopRow(
                    id=shop_id,
                    code=code,
                    name=name,
                    thana=thana,
                    lat=float(lat),
                    lng=float(lng),
                    collected_kg=_to_kg(total),
                    dropoffs_count=int(count),
                )
                for shop_id, code, name, thana, lat, lng, total, count in rows
            ]

    async def list_sku_breakdown(self, company_id: UUID) -> list[SkuBreakdownRow]:
        async with self._session_factory() as session:
            kg_sum = func.coalesce(func.sum(DropoffShareOrm.kg), Decimal("0.000"))
            stmt = (
                select(
                    SkuOrm.id,
                    BrandOrm.key,
                    SkuOrm.name,
                    SkuOrm.pack_type,
                    SkuOrm.epr_category,
                    func.coalesce(func.sum(DropoffShareOrm.items), 0),
                    kg_sum,
                )
                .join(DropoffOrm, DropoffOrm.id == DropoffShareOrm.dropoff_id)
                .join(BrandOrm, BrandOrm.id == DropoffShareOrm.brand_id)
                .join(SkuOrm, SkuOrm.id == DropoffShareOrm.sku_id)
                .where(
                    BrandOrm.company_id == company_id,
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                )
                .group_by(
                    SkuOrm.id,
                    BrandOrm.key,
                    SkuOrm.name,
                    SkuOrm.pack_type,
                    SkuOrm.epr_category,
                )
                .order_by(kg_sum.desc(), SkuOrm.name.asc())
            )
            rows = (await session.execute(stmt)).all()
            return [
                SkuBreakdownRow(
                    sku_id=sku_id,
                    brand=brand_key,
                    name=name,
                    pack_type=PackType(pack_type),
                    epr_category=EprCategory(epr_cat),
                    items=int(items),
                    kg=_to_kg(total),
                )
                for sku_id, brand_key, name, pack_type, epr_cat, items, total in rows
            ]

    async def list_ledger_refs(
        self,
        company_id: UUID,
        *,
        limit: int = 100,
    ) -> list[BrandLedgerRefRow]:
        async with self._session_factory() as session:
            stmt = (
                select(
                    LedgerEntryOrm.seq,
                    LedgerEntryOrm.event_type,
                    DropoffOrm.id,
                    DropoffOrm.code,
                    LedgerEntryOrm.hash,
                    LedgerEntryOrm.created_at,
                )
                .distinct(LedgerEntryOrm.seq)
                .join(DropoffOrm, DropoffOrm.id == LedgerEntryOrm.entity_id)
                .join(DropoffShareOrm, DropoffShareOrm.dropoff_id == DropoffOrm.id)
                .join(BrandOrm, BrandOrm.id == DropoffShareOrm.brand_id)
                .where(
                    LedgerEntryOrm.entity_type == "dropoff",
                    BrandOrm.company_id == company_id,
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                )
                .order_by(LedgerEntryOrm.seq.desc())
                .limit(limit)
            )
            rows = (await session.execute(stmt)).all()
            return [
                BrandLedgerRefRow(
                    seq=int(seq),
                    event_type=str(event_type),
                    dropoff_id=dropoff_id,
                    dropoff_code=str(dropoff_code),
                    hash=str(entry_hash),
                    created_at=created_at,
                )
                for seq, event_type, dropoff_id, dropoff_code, entry_hash, created_at in rows
            ]
