"""Unit-weight-corrected split of a batch across brands (BR-13, FR-BRD-03).

    kg_b = W * (n_b * g_b) / sum_k(n_k * g_k)

Items whose brand is unknown keep their weight in an unattributed share (`brand_id is None`),
which is never handed to a brand.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal
from statistics import median
from uuid import UUID

from phero.domain.model.verification import CLASS_EPR_CATEGORY, DetectorClass
from phero.domain.values import EprCategory, Kg

_KG_STEP = Decimal("0.001")
_PCT_STEP = Decimal("0.01")
_HUNDRED = Decimal("100")
_GRAMS_PER_KG = Decimal("1000")


@dataclass(frozen=True, slots=True)
class SkuWeight:
    """One row of the weighing table: what a single empty pack weighs."""

    sku_id: UUID
    brand_id: UUID
    detector_class: DetectorClass
    epr_category: EprCategory
    unit_weight_g: Decimal

    def __post_init__(self) -> None:
        if self.unit_weight_g <= 0:
            raise ValueError("unit_weight_g must be positive")


@dataclass(frozen=True, slots=True)
class MatItem:
    """One item on the mat with the unit weight and category used for the split."""

    brand_id: UUID | None
    sku_id: UUID | None
    epr_category: EprCategory
    unit_weight_g: Decimal


@dataclass(frozen=True, slots=True)
class WeightShare:
    """Part of the typed weight credited to one brand (or to nobody) in one EPR category."""

    brand_id: UUID | None
    sku_id: UUID | None
    epr_category: EprCategory
    items: int
    share_pct: Decimal
    kg: Kg


class WeightTable:
    """Looks up the unit weight of an item from its brand and detector class."""

    def __init__(
        self,
        skus: Iterable[SkuWeight],
        *,
        fallback_g: Mapping[DetectorClass, Decimal],
    ) -> None:
        """`fallback_g` gives a typical weight for classes that have no SKU at all."""
        missing = [c.value for c in DetectorClass if c not in fallback_g]
        if missing:
            raise ValueError(f"fallback_g is missing classes: {missing}")
        self._by_brand: dict[tuple[UUID, DetectorClass], list[SkuWeight]] = {}
        by_class: dict[DetectorClass, list[Decimal]] = {}
        for sku in skus:
            self._by_brand.setdefault((sku.brand_id, sku.detector_class), []).append(sku)
            by_class.setdefault(sku.detector_class, []).append(sku.unit_weight_g)
        self._class_g = {
            c: median(by_class[c]) if c in by_class else fallback_g[c] for c in DetectorClass
        }

    def item(self, detector_class: DetectorClass, brand_id: UUID | None) -> MatItem:
        """Resolve one detected item; an unknown brand gets its class's median weight."""
        matches = self._by_brand.get((brand_id, detector_class), []) if brand_id else []
        if len(matches) == 1:
            sku = matches[0]
            return MatItem(sku.brand_id, sku.sku_id, sku.epr_category, sku.unit_weight_g)
        if matches:
            # Several packs of one brand look alike to the detector: keep the brand, not the SKU.
            weight = median(s.unit_weight_g for s in matches)
        else:
            weight = self._class_g[detector_class]
        return MatItem(brand_id, None, CLASS_EPR_CATEGORY[detector_class], weight)


def expected_kg(items: Iterable[MatItem]) -> Decimal:
    """Weight the items on the mat should have: sum(n_k * g_k), in kg."""
    return sum((i.unit_weight_g for i in items), Decimal(0)) / _GRAMS_PER_KG


def split_weight(typed_kg: Kg, items: Sequence[MatItem]) -> list[WeightShare]:
    """Split the typed weight into shares that add up to it exactly, gram for gram."""
    if not items:
        # Nothing was recognised, so nobody is credited and the category stays open.
        return [
            WeightShare(None, None, EprCategory.OTHER, 0, _HUNDRED.quantize(_PCT_STEP), typed_kg)
        ]

    groups: dict[tuple[UUID | None, EprCategory], list[MatItem]] = {}
    for item in items:
        groups.setdefault((item.brand_id, item.epr_category), []).append(item)

    grams = [sum((i.unit_weight_g for i in group), Decimal(0)) for group in groups.values()]
    kgs = _apportion(typed_kg.value, grams, _KG_STEP)
    pcts = _apportion(_HUNDRED, grams, _PCT_STEP)

    shares = []
    for ((brand_id, category), group), kg, pct in zip(groups.items(), kgs, pcts, strict=True):
        sku_ids = {i.sku_id for i in group}
        sku_id = next(iter(sku_ids)) if len(sku_ids) == 1 else None
        shares.append(WeightShare(brand_id, sku_id, category, len(group), pct, Kg(kg)))
    return shares


def unattributed_item_ratio(items: Sequence[MatItem]) -> Decimal:
    """Fraction of items (by count) whose brand is unknown; 1 when nothing was recognised."""
    if not items:
        return Decimal(1)
    unknown = sum(1 for i in items if i.brand_id is None)
    return Decimal(unknown) / Decimal(len(items))


def _apportion(total: Decimal, weights: Sequence[Decimal], step: Decimal) -> list[Decimal]:
    """Divide `total` by weight in whole steps, giving leftovers to the largest remainders."""
    weight_sum = sum(weights, Decimal(0))
    exact = [total * w / weight_sum for w in weights]
    parts = [e.quantize(step, rounding=ROUND_DOWN) for e in exact]
    left = int((total - sum(parts, Decimal(0))) / step)
    by_remainder = sorted(range(len(parts)), key=lambda i: exact[i] - parts[i], reverse=True)
    for i in by_remainder[:left]:
        parts[i] += step
    return parts
