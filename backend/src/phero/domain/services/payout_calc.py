"""Pure Decimal payout and shop-commission calculations (BR-01, BR-02, buildplan §3.6)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from phero.domain.values import Kg, Taka

_WHOLE_TAKA = Decimal("1")
_TWO_DP = Decimal("0.01")


def calculate_collector_payout(typed_kg: Kg, *, tk_per_kg: Decimal) -> Taka:
    """Compute collector payout rounded half-up to nearest whole taka (BR-01: 2.8 kg -> Tk 34)."""
    if not isinstance(tk_per_kg, Decimal):
        raise TypeError("tk_per_kg must be a Decimal")
    if tk_per_kg < Decimal("0"):
        raise ValueError("tk_per_kg cannot be negative")
    raw = typed_kg.value * tk_per_kg
    whole = raw.quantize(_WHOLE_TAKA, rounding=ROUND_HALF_UP)
    return Taka(whole.quantize(_TWO_DP))


def calculate_shop_commission(typed_kg: Kg, *, commission_per_kg: Decimal) -> Taka:
    """Compute shop commission at 2 decimal places (BR-02: 2.8 kg x Tk 3 = Tk 8.40)."""
    if not isinstance(commission_per_kg, Decimal):
        raise TypeError("commission_per_kg must be a Decimal")
    if commission_per_kg < Decimal("0"):
        raise ValueError("commission_per_kg cannot be negative")
    raw = (typed_kg.value * commission_per_kg).quantize(_TWO_DP, rounding=ROUND_HALF_UP)
    return Taka(raw)
