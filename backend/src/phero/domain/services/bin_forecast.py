"""Pure Decimal EWMA bin-fill forecasting service (BE-15, FR-SHOP-05, FR-PICK-01)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

_KG_QUANT = Decimal("0.001")
_PCT_QUANT = Decimal("0.1")
_HOURS_QUANT = Decimal("0.1")
_HUNDRED = Decimal("100")
_HOURS_PER_DAY = Decimal("24")

DEFAULT_EWMA_ALPHA = Decimal("0.30")
DUE_FILL_THRESHOLD_RATIO = Decimal("0.80")


@dataclass(frozen=True, slots=True)
class BinForecastMetrics:
    """Computed bin utilization, EWMA daily collection rate, and 24h pickup-due status."""

    fill_pct: Decimal
    ewma_daily_kg: Decimal
    projected_24h_kg: Decimal
    projected_24h_fill_pct: Decimal
    hours_to_threshold: Decimal | None
    due_for_pickup: bool


def compute_ewma_daily_kg(
    daily_kg_series: list[Decimal],
    *,
    alpha: Decimal = DEFAULT_EWMA_ALPHA,
) -> Decimal:
    """Compute exponentially weighted moving average of daily verified kg (oldest -> newest)."""
    if not daily_kg_series:
        return Decimal("0.000")
    if not (Decimal("0") < alpha <= Decimal("1")):
        raise ValueError("EWMA alpha must be in (0, 1].")
    ewma = daily_kg_series[0]
    one_minus_alpha = Decimal("1") - alpha
    for value in daily_kg_series[1:]:
        ewma = alpha * value + one_minus_alpha * ewma
    return ewma.quantize(_KG_QUANT, rounding=ROUND_HALF_UP)


def forecast_shop_bin(
    *,
    bin_capacity_kg: Decimal,
    bin_current_kg: Decimal,
    daily_kg_series: list[Decimal],
    alpha: Decimal = DEFAULT_EWMA_ALPHA,
    threshold_ratio: Decimal = DUE_FILL_THRESHOLD_RATIO,
) -> BinForecastMetrics:
    """Forecast 24h bin fill and mark shop due if it will reach >=80% within 24 h (FR-PICK-01)."""
    cap = bin_capacity_kg.quantize(_KG_QUANT, rounding=ROUND_HALF_UP)
    cur = bin_current_kg.quantize(_KG_QUANT, rounding=ROUND_HALF_UP)
    ewma = compute_ewma_daily_kg(daily_kg_series, alpha=alpha)
    projected = (cur + ewma).quantize(_KG_QUANT, rounding=ROUND_HALF_UP)

    if cap <= Decimal("0"):
        return BinForecastMetrics(
            fill_pct=Decimal("0.0"),
            ewma_daily_kg=ewma,
            projected_24h_kg=projected,
            projected_24h_fill_pct=Decimal("0.0"),
            hours_to_threshold=None,
            due_for_pickup=False,
        )

    fill_pct = (cur / cap * _HUNDRED).quantize(_PCT_QUANT, rounding=ROUND_HALF_UP)
    projected_pct = (projected / cap * _HUNDRED).quantize(_PCT_QUANT, rounding=ROUND_HALF_UP)
    threshold_kg = cap * threshold_ratio

    if cur >= threshold_kg:
        hours_to_threshold: Decimal | None = Decimal("0.0")
    elif ewma > Decimal("0"):
        hours_to_threshold = ((threshold_kg - cur) / ewma * _HOURS_PER_DAY).quantize(
            _HOURS_QUANT, rounding=ROUND_HALF_UP
        )
    else:
        hours_to_threshold = None

    due_for_pickup = projected >= threshold_kg
    return BinForecastMetrics(
        fill_pct=fill_pct,
        ewma_daily_kg=ewma,
        projected_24h_kg=projected,
        projected_24h_fill_pct=projected_pct,
        hours_to_threshold=hours_to_threshold,
        due_for_pickup=due_for_pickup,
    )
