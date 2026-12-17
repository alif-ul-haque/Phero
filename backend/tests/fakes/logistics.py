"""In-memory fake implementing LogisticsQueryRepository (BE-15)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from phero.application.ports.logistics import ShopDailyHistoryRow
from phero.domain.values import DropoffStatus, ShopStatus
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.network import FakeShopRepository

_DHAKA_TZ = timezone(timedelta(hours=6))
_KG_QUANT = Decimal("0.001")
_VERIFIED_STATUSES = {DropoffStatus.APPROVED, DropoffStatus.PAID}


class FakeLogisticsQueryRepository:
    """In-memory bin history query fake mirroring SqlAlchemyLogisticsQueryRepository."""

    def __init__(
        self,
        *,
        shops: FakeShopRepository,
        dropoffs: FakeDropoffRepository,
    ) -> None:
        self._shops = shops
        self._dropoffs = dropoffs

    async def list_approved_shops_daily_history(
        self,
        *,
        since_utc: datetime,
    ) -> list[ShopDailyHistoryRow]:
        approved_shops = await self._shops.list_by_status(status=ShopStatus.APPROVED, limit=1000)
        approved_shops.sort(key=lambda s: s.code)
        by_shop: dict[UUID, dict[date, Decimal]] = {shop.id: {} for shop in approved_shops}

        for dropoff in self._dropoffs.list_all():
            if dropoff.shop_id not in by_shop or dropoff.status not in _VERIFIED_STATUSES:
                continue
            ts = dropoff.decided_at or dropoff.received_at
            if ts < since_utc:
                continue
            day = ts.astimezone(_DHAKA_TZ).date()
            prev = by_shop[dropoff.shop_id].get(day, Decimal("0.000"))
            by_shop[dropoff.shop_id][day] = (prev + dropoff.typed_kg.value).quantize(
                _KG_QUANT, rounding=ROUND_HALF_UP
            )

        return [
            ShopDailyHistoryRow(shop=shop, daily_kg_by_day=by_shop[shop.id])
            for shop in approved_shops
        ]
