"""Does the scale display show the typed weight? (BR-05, FR-VER-05).

The typed weight stays the basis of the payment (BR-12). The photo can only confirm it, contradict
it, or say nothing. Block digits are hard to read, and a wrong reading would hold an honest person,
so in doubt the display counts as unreadable, which never stops a payment.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from phero.domain.model.verification import CheckResult
from phero.domain.reason_codes import ReasonCode
from phero.domain.values import Kg

_WITH_POINT = re.compile(r"\d{1,3}\.\d{1,3}")
# Two digits alone are often a label on the scale, such as "30" for 30 kg.
_WITHOUT_POINT = re.compile(r"\d{3,5}")
_MOST_DECIMALS = 3
# The shop types two decimals, so half a step of rounding is never a mistake.
_ROUNDING_KG = Decimal("0.005")


@dataclass(frozen=True, slots=True)
class ScaleCheck:
    """The check, and the weight on the display when it was read completely."""

    check: CheckResult
    scale_kg: Decimal | None = None


def check_scale(typed_kg: Kg, numbers: Sequence[str], *, tolerance: Decimal) -> ScaleCheck:
    """Compare the typed weight with the numbers that were clearly read in the photo."""
    allowed = max(typed_kg.value * tolerance, _ROUNDING_KG)
    shown = f"{typed_kg} ±{tolerance:%}"

    def fits(kg: Decimal) -> bool:
        return abs(kg - typed_kg.value) <= allowed

    complete = [Decimal(n) for n in numbers if _WITH_POINT.fullmatch(n)]
    for kg in complete:
        if fits(kg):
            passed = CheckResult.passed(ReasonCode.SCALE_MISMATCH, value=kg, threshold=shown)
            return ScaleCheck(passed, kg)

    digits = [n for n in numbers if _WITHOUT_POINT.fullmatch(n)]
    seen = ", ".join([*map(str, complete), *digits]) or None
    unreadable = CheckResult.raised(ReasonCode.SCALE_UNREADABLE, value=seen, threshold=shown)
    if len(complete) + len(digits) != 1:
        return ScaleCheck(unreadable)  # Nothing, or also a price: we cannot tell which is which.
    if complete:
        kg = complete[0]
        return ScaleCheck(
            CheckResult.raised(ReasonCode.SCALE_MISMATCH, value=kg, threshold=shown), kg
        )
    # The small point was not read. "245" can be 24.5 or 2.45: enough to contradict, not to confirm.
    places = (Decimal(digits[0]).scaleb(-n) for n in range(_MOST_DECIMALS + 1))
    if any(fits(kg) for kg in places):
        return ScaleCheck(unreadable)
    return ScaleCheck(CheckResult.raised(ReasonCode.SCALE_MISMATCH, value=seen, threshold=shown))
