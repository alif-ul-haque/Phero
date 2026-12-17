"""Admin bin-fill & 24h EWMA pickup-due forecast use case (BE-15, FR-SHOP-05, FR-PICK-01)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from phero.application.ports.logistics import LogisticsQueryRepository
from phero.domain.services.bin_forecast import (
    DEFAULT_EWMA_ALPHA,
    DUE_FILL_THRESHOLD_RATIO,
    forecast_shop_bin,
)

_DHAKA_TZ = timezone(timedelta(hours=6))
DEFAULT_EWMA_WINDOW_DAYS = 14


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class ShopBinForecastResult:
    """Forecasted bin status for one approved partner shop."""

    shop_id: UUID
    shop_code: str
    shop_name: str
    thana: str
    lat: float
    lng: float
    bin_capacity_kg: Decimal
    bin_current_kg: Decimal
    fill_pct: Decimal
    ewma_daily_kg: Decimal
    projected_24h_kg: Decimal
    projected_24h_fill_pct: Decimal
    hours_to_threshold: Decimal | None
    due_for_pickup: bool


@dataclass(frozen=True, slots=True)
class BinForecastOverview:
    """Summary of all approved partner shop bins and how many are due for pickup."""

    total_shops: int
    due_count: int
    items: list[ShopBinForecastResult]
    generated_at: datetime


class GetBinForecasts:
    """Compute 14-day EWMA daily collection rate and 24h pickup-due status per approved shop."""

    def __init__(
        self,
        *,
        logistics_query_repo: LogisticsQueryRepository,
        window_days: int = DEFAULT_EWMA_WINDOW_DAYS,
        alpha: Decimal = DEFAULT_EWMA_ALPHA,
        threshold_ratio: Decimal = DUE_FILL_THRESHOLD_RATIO,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._repo = logistics_query_repo
        self._window_days = window_days
        self._alpha = alpha
        self._threshold_ratio = threshold_ratio
        self._clock = clock

    async def execute(self, *, due_only: bool = False) -> BinForecastOverview:
        now = self._clock()
        now_dhaka = now.astimezone(_DHAKA_TZ)
        today_dhaka = now_dhaka.date()
        start_day = today_dhaka - timedelta(days=self._window_days - 1)
        since_utc = datetime(
            start_day.year, start_day.month, start_day.day, 0, 0, 0, tzinfo=_DHAKA_TZ
        ).astimezone(UTC)

        rows = await self._repo.list_approved_shops_daily_history(since_utc=since_utc)
        ordered_days = [start_day + timedelta(days=offset) for offset in range(self._window_days)]

        all_items: list[ShopBinForecastResult] = []
        for row in rows:
            series = [row.daily_kg_by_day.get(day, Decimal("0.000")) for day in ordered_days]
            metrics = forecast_shop_bin(
                bin_capacity_kg=row.shop.bin_capacity_kg.value,
                bin_current_kg=row.shop.bin_current_kg.value,
                daily_kg_series=series,
                alpha=self._alpha,
                threshold_ratio=self._threshold_ratio,
            )
            all_items.append(
                ShopBinForecastResult(
                    shop_id=row.shop.id,
                    shop_code=row.shop.code,
                    shop_name=row.shop.name,
                    thana=row.shop.thana,
                    lat=row.shop.lat,
                    lng=row.shop.lng,
                    bin_capacity_kg=row.shop.bin_capacity_kg.value,
                    bin_current_kg=row.shop.bin_current_kg.value,
                    fill_pct=metrics.fill_pct,
                    ewma_daily_kg=metrics.ewma_daily_kg,
                    projected_24h_kg=metrics.projected_24h_kg,
                    projected_24h_fill_pct=metrics.projected_24h_fill_pct,
                    hours_to_threshold=metrics.hours_to_threshold,
                    due_for_pickup=metrics.due_for_pickup,
                )
            )

        all_items.sort(
            key=lambda item: (not item.due_for_pickup, -item.projected_24h_fill_pct, item.shop_code)
        )
        due_count = sum(1 for item in all_items if item.due_for_pickup)
        filtered = [item for item in all_items if item.due_for_pickup] if due_only else all_items

        return BinForecastOverview(
            total_shops=len(all_items),
            due_count=due_count,
            items=filtered,
            generated_at=now,
        )
