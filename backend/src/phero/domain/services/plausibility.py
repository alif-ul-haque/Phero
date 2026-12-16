"""Is the typed weight believable for the items on the mat? (BR-06, FR-INT-05)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from phero.domain.model.verification import CheckResult
from phero.domain.reason_codes import ReasonCode
from phero.domain.values import Kg

_RATIO_STEP = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class PlausibilityLimits:
    """Configured thresholds; the ratio is typed kg divided by expected kg."""

    min_ratio: Decimal
    max_ratio: Decimal
    full_batch_max_kg: Decimal


def is_full_batch(typed_kg: Kg, *, all_items_on_mat: bool, limits: PlausibilityLimits) -> bool:
    """The whole batch is on the mat when the shop says so, or when the batch is small."""
    return all_items_on_mat or typed_kg.value <= limits.full_batch_max_kg


def check_plausibility(
    typed_kg: Kg,
    expected_kg: Decimal,
    *,
    all_items_on_mat: bool,
    limits: PlausibilityLimits,
) -> CheckResult | None:
    """Return the check, or None when the mat only shows a sample and no ratio exists."""
    if not is_full_batch(typed_kg, all_items_on_mat=all_items_on_mat, limits=limits):
        return None

    threshold = f"{limits.min_ratio}-{limits.max_ratio}"
    if expected_kg <= 0:
        return CheckResult.raised(ReasonCode.WEIGHT_IMPLAUSIBLE, threshold=threshold)

    ratio = typed_kg.value / expected_kg
    shown = ratio.quantize(_RATIO_STEP, rounding=ROUND_HALF_UP)
    if limits.min_ratio <= ratio <= limits.max_ratio:
        return CheckResult.passed(ReasonCode.WEIGHT_IMPLAUSIBLE, value=shown, threshold=threshold)
    return CheckResult.raised(ReasonCode.WEIGHT_IMPLAUSIBLE, value=shown, threshold=threshold)
