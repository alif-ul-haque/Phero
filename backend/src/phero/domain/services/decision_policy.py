"""Deterministic PAY / HOLD / BLOCK / RETAKE policy (SRS Appendix A, FR-DEC-01).

No model and no LLM takes part here: the decision is a pure function of the check results.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from phero.domain.reason_codes import ReasonCode, Severity, severity_of


class Decision(StrEnum):
    PAY = "PAY"
    HOLD = "HOLD"
    BLOCK = "BLOCK"
    RETAKE = "RETAKE"


@dataclass(frozen=True, slots=True)
class DecisionOutcome:
    """The decision and the codes that caused it (warnings never appear as reasons)."""

    decision: Decision
    reasons: tuple[ReasonCode, ...] = ()


def decide(
    raised: Iterable[ReasonCode],
    *,
    quality_failures: Iterable[ReasonCode] = (),
    quality_ok: bool = True,
    retakes: int,
    max_retakes: int,
) -> DecisionOutcome:
    """Apply the policy in its fixed order: block, then retake, then hold, then pay."""
    codes = tuple(dict.fromkeys(raised))
    failures = tuple(dict.fromkeys(quality_failures))

    blocking = tuple(c for c in codes if severity_of(c) is Severity.BLOCK)
    if blocking:
        return DecisionOutcome(Decision.BLOCK, blocking)

    if not quality_ok and retakes < max_retakes:
        return DecisionOutcome(Decision.RETAKE, failures)

    # A quality code found after the photo passed the gate (an empty mat) needs a person.
    holding = tuple(c for c in codes if severity_of(c) in (Severity.HOLD, Severity.QUALITY))
    if not quality_ok:
        holding = tuple(
            dict.fromkeys((*failures, ReasonCode.RETAKES_EXHAUSTED, *holding)),
        )
    if holding:
        return DecisionOutcome(Decision.HOLD, holding)

    return DecisionOutcome(Decision.PAY)
