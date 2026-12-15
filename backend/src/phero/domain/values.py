"""Core domain value objects (Decimal-backed, pure Python)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

_KG_QUANT = Decimal("0.001")
_TAKA_QUANT = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class Kg:
    """Weight in kilograms stored as a non-negative Decimal with 3 decimal places."""

    value: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.value, Decimal):
            raise TypeError("Kg requires a Decimal value, never float")
        if self.value < Decimal("0"):
            raise ValueError("Kg cannot be negative")
        object.__setattr__(self, "value", self.value.quantize(_KG_QUANT, rounding=ROUND_HALF_UP))

    def __str__(self) -> str:
        return f"{self.value:.3f}"


@dataclass(frozen=True, slots=True)
class Taka:
    """Bangladeshi Taka amount stored as a non-negative Decimal with 2 decimal places."""

    value: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.value, Decimal):
            raise TypeError("Taka requires a Decimal value, never float")
        if self.value < Decimal("0"):
            raise ValueError("Taka cannot be negative")
        object.__setattr__(self, "value", self.value.quantize(_TAKA_QUANT, rounding=ROUND_HALF_UP))

    def __str__(self) -> str:
        return f"{self.value:.2f}"
