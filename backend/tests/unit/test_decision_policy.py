"""Every branch of the decision policy (SRS Appendix A, FR-DEC-01)."""

from __future__ import annotations

import pytest

from phero.domain.model.verification import (
    CLASS_EPR_CATEGORY,
    CheckOutcome,
    CheckResult,
    DetectorClass,
)
from phero.domain.reason_codes import ReasonCode, Severity, severity_of
from phero.domain.services.decision_policy import Decision, decide
from phero.presentation.schemas import common as api

HOLD_CODES = [
    ReasonCode.SIMILAR_PHOTO,
    ReasonCode.GPS_FAR,
    ReasonCode.OVER_DAILY_CAP,
    ReasonCode.WEIGHT_IMPLAUSIBLE,
    ReasonCode.SCALE_MISMATCH,
    ReasonCode.VELOCITY_COLLECTOR,
    ReasonCode.VELOCITY_SHOP,
    ReasonCode.EXIF_TIME_SKEW,
    ReasonCode.ANOMALY_HIGH,
    ReasonCode.RETAKES_EXHAUSTED,
    ReasonCode.MODEL_ERROR,
    ReasonCode.CHECK_ERROR,
]
WARN_CODES = [
    ReasonCode.GPS_MISSING,
    ReasonCode.EXIF_MISSING,
    ReasonCode.SCALE_UNREADABLE,
    ReasonCode.UNKNOWN_SHARE_HIGH,
]


def test_clean_dropoff_is_paid() -> None:
    outcome = decide([], retakes=0, max_retakes=2)
    assert outcome.decision is Decision.PAY
    assert outcome.reasons == ()


@pytest.mark.parametrize("code", [ReasonCode.DUP_EXACT, ReasonCode.DUP_NEAR])
def test_duplicate_photo_is_blocked(code: ReasonCode) -> None:
    assert decide([code], retakes=0, max_retakes=2).decision is Decision.BLOCK


@pytest.mark.parametrize("code", HOLD_CODES)
def test_every_hold_code_holds(code: ReasonCode) -> None:
    outcome = decide([code], retakes=0, max_retakes=2)
    assert outcome.decision is Decision.HOLD
    assert outcome.reasons == (code,)


@pytest.mark.parametrize("code", WARN_CODES)
def test_warnings_never_change_the_decision(code: ReasonCode) -> None:
    assert decide([code], retakes=0, max_retakes=2).decision is Decision.PAY


def test_block_wins_over_retake_and_hold() -> None:
    outcome = decide(
        [ReasonCode.OVER_DAILY_CAP, ReasonCode.DUP_EXACT],
        quality_ok=False,
        quality_failures=[ReasonCode.QUALITY_BLUR],
        retakes=0,
        max_retakes=2,
    )
    assert outcome.decision is Decision.BLOCK
    assert outcome.reasons == (ReasonCode.DUP_EXACT,)


def test_bad_photo_asks_for_retake_twice_then_holds_at06() -> None:
    decisions = [
        decide(
            [],
            quality_ok=False,
            quality_failures=[ReasonCode.QUALITY_BLUR],
            retakes=used,
            max_retakes=2,
        )
        for used in (0, 1, 2)
    ]
    assert [d.decision for d in decisions] == [Decision.RETAKE, Decision.RETAKE, Decision.HOLD]
    assert decisions[2].reasons == (ReasonCode.QUALITY_BLUR, ReasonCode.RETAKES_EXHAUSTED)


def test_every_code_has_the_expected_severity() -> None:
    by_severity = {s: {c for c in ReasonCode if severity_of(c) is s} for s in Severity}
    assert by_severity[Severity.HOLD] == set(HOLD_CODES)
    assert by_severity[Severity.WARN] == set(WARN_CODES)
    assert by_severity[Severity.BLOCK] == {ReasonCode.DUP_EXACT, ReasonCode.DUP_NEAR}


def test_check_result_rejects_an_outcome_that_contradicts_its_code() -> None:
    raised = CheckResult.raised(ReasonCode.GPS_FAR, value=240, threshold=100)
    assert (raised.outcome, raised.value, raised.threshold) == (CheckOutcome.HOLD, "240", "100")
    with pytest.raises(ValueError, match="cannot have outcome"):
        CheckResult(ReasonCode.GPS_MISSING, CheckOutcome.HOLD)


def test_domain_codes_match_the_published_api() -> None:
    assert {c.value for c in ReasonCode} == {c.value for c in api.ReasonCode}
    assert {c.value for c in DetectorClass} == {c.value for c in api.DetectorClass}
    assert {c.value for c in CheckOutcome} == {c.value for c in api.CheckResult}
    assert set(CLASS_EPR_CATEGORY) == set(DetectorClass)
