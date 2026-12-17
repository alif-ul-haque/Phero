"""SQLAlchemy 2.0 implementation of LogisticsQueryRepository (BE-15, FR-PICK-01)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.logistics import ShopDailyHistoryRow
from phero.application.ports.network import ShopRecord
from phero.domain.values import DropoffStatus, Kg, ShopStatus, Taka
from phero.infrastructure.db.orm import DropoffOrm, ShopOrm

_KG_QUANT = Decimal("0.001")
_VERIFIED_STATUSES = (DropoffStatus.APPROVED.value, DropoffStatus.PAID.value)


def _to_kg(value: object) -> Decimal:
    raw = value if isinstance(value, Decimal) else Decimal(str(value))
    return raw.quantize(_KG_QUANT, rounding=ROUND_HALF_UP)


def _to_shop_record(row: ShopOrm) -> ShopRecord:
    return ShopRecord(
        id=row.id,
        code=row.code,
        owner_user_id=row.owner_user_id,
        name=row.name,
        owner_name=row.owner_name,
        phone=row.phone,
        thana=row.thana,
        address=row.address,
        lat=float(row.lat),
        lng=float(row.lng),
        status=ShopStatus(row.status),
        bin_capacity_kg=Kg(row.bin_capacity_kg),
        bin_current_kg=Kg(row.bin_current_kg),
        commission_bdt_per_kg=Taka(row.commission_bdt_per_kg),
        applied_at=row.applied_at,
        approved_at=row.approved_at,
        approved_by=row.approved_by,
    )


class SqlAlchemyLogisticsQueryRepository:
    """Read-only PostgreSQL queries for approved partner shop bin fill and daily kg series."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def list_approved_shops_daily_history(
        self,
        *,
        since_utc: datetime,
    ) -> list[ShopDailyHistoryRow]:
        ts_expr = func.coalesce(DropoffOrm.decided_at, DropoffOrm.received_at)
        day_expr = cast(func.timezone("Asia/Dhaka", ts_expr), Date)
        async with self._session_factory() as session:
            shops_stmt = (
                select(ShopOrm)
                .where(ShopOrm.status == ShopStatus.APPROVED.value)
                .order_by(ShopOrm.code.asc())
            )
            shop_rows = (await session.execute(shops_stmt)).scalars().all()
            if not shop_rows:
                return []

            shop_ids = [s.id for s in shop_rows]
            daily_stmt = (
                select(
                    DropoffOrm.shop_id,
                    day_expr,
                    func.coalesce(func.sum(DropoffOrm.typed_kg), Decimal("0.000")),
                )
                .where(
                    DropoffOrm.shop_id.in_(shop_ids),
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                    ts_expr >= since_utc,
                )
                .group_by(DropoffOrm.shop_id, day_expr)
            )
            daily_rows = (await session.execute(daily_stmt)).all()

            by_shop: dict[UUID, dict[date, Decimal]] = {sid: {} for sid in shop_ids}
            for shop_id, day_val, total_kg in daily_rows:
                day_obj = day_val if isinstance(day_val, date) else date.fromisoformat(str(day_val))
                by_shop[shop_id][day_obj] = _to_kg(total_kg)

            return [
                ShopDailyHistoryRow(
                    shop=_to_shop_record(shop),
                    daily_kg_by_day=by_shop[shop.id],
                )
                for shop in shop_rows
            ]
