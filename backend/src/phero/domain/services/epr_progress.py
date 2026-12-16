"""Pure EPR progress calculations and destination mapping (FR-EPR-01..03, BR-14, FR-PICK-03)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from phero.domain.values import DestinationKind, EprCategory, PackType

_KG_QUANT = Decimal("0.001")
_PCT_TARGET_QUANT = Decimal("0.01")
_PCT_PROGRESS_QUANT = Decimal("0.1")
_HUNDRED = Decimal("100")

CANONICAL_EPR_CATEGORIES: tuple[EprCategory, ...] = (
    EprCategory.RIGID,
    EprCategory.FLEXIBLE,
    EprCategory.EPS,
    EprCategory.SINGLE_USE,
    EprCategory.OTHER,
)


@dataclass(frozen=True, slots=True)
class CategoryProgressMetrics:
    """Computed EPR obligation targets and attainment for one category."""

    category: EprCategory
    placed_on_market_kg: Decimal
    collect_target_pct: Decimal
    recycle_target_pct: Decimal
    target_kg: Decimal
    collected_kg: Decimal
    progress_pct: Decimal


def default_epr_targets(epr_year: int) -> tuple[Decimal, Decimal]:
    """Return (collect_target_pct, recycle_target_pct) under Bangladesh 2026 EPR guideline (BR-14).

    Years 1-2: collect 15%, recycle 7.5%.
    Years 3+:  collect 30%, recycle 15%.
    """
    if epr_year < 1:
        raise ValueError("epr_year must be >= 1")
    if epr_year <= 2:
        return Decimal("15.00"), Decimal("7.50")
    return Decimal("30.00"), Decimal("15.00")


def compute_category_progress(
    category: EprCategory,
    *,
    placed_on_market_kg: Decimal,
    collect_target_pct: Decimal,
    recycle_target_pct: Decimal,
    collected_kg: Decimal,
) -> CategoryProgressMetrics:
    """Compute target_kg and progress_pct using exact Decimal ROUND_HALF_UP arithmetic."""
    pom = placed_on_market_kg.quantize(_KG_QUANT, rounding=ROUND_HALF_UP)
    collect_pct = collect_target_pct.quantize(_PCT_TARGET_QUANT, rounding=ROUND_HALF_UP)
    recycle_pct = recycle_target_pct.quantize(_PCT_TARGET_QUANT, rounding=ROUND_HALF_UP)
    collected = collected_kg.quantize(_KG_QUANT, rounding=ROUND_HALF_UP)

    target_kg = (pom * collect_pct / _HUNDRED).quantize(_KG_QUANT, rounding=ROUND_HALF_UP)
    if target_kg > Decimal("0"):
        progress_pct = (collected / target_kg * _HUNDRED).quantize(
            _PCT_PROGRESS_QUANT, rounding=ROUND_HALF_UP
        )
    else:
        progress_pct = Decimal("0.0")

    return CategoryProgressMetrics(
        category=category,
        placed_on_market_kg=pom,
        collect_target_pct=collect_pct,
        recycle_target_pct=recycle_pct,
        target_kg=target_kg,
        collected_kg=collected,
        progress_pct=progress_pct,
    )


def destination_for_pack_type(pack_type: PackType) -> DestinationKind:
    """Map packaging type to its primary end-of-life destination (FR-PICK-03)."""
    if pack_type == PackType.MULTILAYER:
        return DestinationKind.ENERGY_RECOVERY
    return DestinationKind.RECYCLER
