"""SQLAlchemy 2.0 implementation of PassportQueryRepository (BE-11, FR-PASS-01)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.passport import PassportDailyRow, PassportShopRow
from phero.domain.values import DropoffStatus
from phero.infrastructure.db.orm import DropoffOrm, ShopOrm

_KG_QUANT = Decimal("0.001")
_TAKA_QUANT = Decimal("0.01")
_VERIFIED_STATUSES = (DropoffStatus.APPROVED.value, DropoffStatus.PAID.value)


def _to_dec(value: object, quant: Decimal) -> Decimal:
    raw = value if isinstance(value, Decimal) else Decimal(str(value))
    return raw.quantize(quant, rounding=ROUND_HALF_UP)


class SqlAlchemyPassportQueryRepository:
    """Read-only PostgreSQL queries backing Picker Passport daily totals and shops used."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def list_daily_totals(
        self,
        collector_id: UUID,
        *,
        since_utc: datetime,
    ) -> list[PassportDailyRow]:
        ts_expr = func.coalesce(DropoffOrm.decided_at, DropoffOrm.received_at)
        day_expr = cast(func.timezone("Asia/Dhaka", ts_expr), Date)
        async with self._session_factory() as session:
            stmt = (
                select(
                    day_expr,
                    func.count(DropoffOrm.id),
                    func.coalesce(func.sum(DropoffOrm.typed_kg), Decimal("0.000")),
                    func.coalesce(func.sum(DropoffOrm.payout_bdt), Decimal("0.00")),
                )
                .where(
                    DropoffOrm.collector_id == collector_id,
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                    ts_expr >= since_utc,
                )
                .group_by(day_expr)
                .order_by(day_expr.asc())
            )
            rows = (await session.execute(stmt)).all()
            return [
                PassportDailyRow(
                    day=day if isinstance(day, date) else date.fromisoformat(str(day)),
                    dropoffs_count=int(count),
                    verified_kg=_to_dec(kg, _KG_QUANT),
                    income_bdt=_to_dec(income, _TAKA_QUANT),
                )
                for day, count, kg, income in rows
            ]

    async def list_shops_used(
        self,
        collector_id: UUID,
        *,
        since_utc: datetime,
    ) -> list[PassportShopRow]:
        ts_expr = func.coalesce(DropoffOrm.decided_at, DropoffOrm.received_at)
        kg_sum = func.coalesce(func.sum(DropoffOrm.typed_kg), Decimal("0.000"))
        async with self._session_factory() as session:
            stmt = (
                select(
                    ShopOrm.id,
                    ShopOrm.code,
                    ShopOrm.name,
                    ShopOrm.thana,
                    func.count(DropoffOrm.id),
                    kg_sum,
                )
                .join(ShopOrm, ShopOrm.id == DropoffOrm.shop_id)
                .where(
                    DropoffOrm.collector_id == collector_id,
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                    ts_expr >= since_utc,
                )
                .group_by(ShopOrm.id, ShopOrm.code, ShopOrm.name, ShopOrm.thana)
                .order_by(kg_sum.desc(), ShopOrm.code.asc())
            )
            rows = (await session.execute(stmt)).all()
            return [
                PassportShopRow(
                    shop_id=shop_id,
                    shop_code=str(code),
                    shop_name=str(name),
                    thana=str(thana),
                    dropoffs_count=int(count),
                    verified_kg=_to_dec(kg, _KG_QUANT),
                )
                for shop_id, code, name, thana, count, kg in rows
            ]

    async def get_first_verified_at(self, collector_id: UUID) -> datetime | None:
        ts_expr = func.coalesce(DropoffOrm.decided_at, DropoffOrm.received_at)
        async with self._session_factory() as session:
            stmt = select(func.min(ts_expr)).where(
                DropoffOrm.collector_id == collector_id,
                DropoffOrm.status.in_(_VERIFIED_STATUSES),
            )
            return (await session.execute(stmt)).scalar_one_or_none()
