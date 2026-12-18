"""Logistics read-query port for bin EWMA forecasting and pickup routing (BE-15/BE-16)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from phero.application.ports.network import ShopRecord


@dataclass(frozen=True, slots=True)
class ShopDailyHistoryRow:
    """Approved partner shop paired with its Asia/Dhaka daily verified kg history."""

    shop: ShopRecord
    daily_kg_by_day: dict[date, Decimal]


class LogisticsQueryRepository(Protocol):
    """Read-only queries supporting bin fill forecasts (BE-15) and pickup planning (BE-16)."""

    async def list_approved_shops_daily_history(
        self,
        *,
        since_utc: datetime,
    ) -> list[ShopDailyHistoryRow]: ...
