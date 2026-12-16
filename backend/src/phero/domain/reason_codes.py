"""Reason codes and their fixed severity (SRS Appendix A, FR-INT-09)."""

from __future__ import annotations

from enum import StrEnum


class Severity(StrEnum):
    """How strongly a raised reason code affects the decision."""

    QUALITY = "quality"
    WARN = "warn"
    HOLD = "hold"
    BLOCK = "block"


class ReasonCode(StrEnum):
    """Stable codes the frontend maps to Bangla and English messages."""

    QUALITY_BLUR = "QUALITY_BLUR"
    QUALITY_DARK = "QUALITY_DARK"
    QUALITY_NO_MAT = "QUALITY_NO_MAT"
    QUALITY_TOO_FEW_ITEMS = "QUALITY_TOO_FEW_ITEMS"
    RETAKES_EXHAUSTED = "RETAKES_EXHAUSTED"
    DUP_EXACT = "DUP_EXACT"
    DUP_NEAR = "DUP_NEAR"
    SIMILAR_PHOTO = "SIMILAR_PHOTO"
    GPS_FAR = "GPS_FAR"
    GPS_MISSING = "GPS_MISSING"
    OVER_DAILY_CAP = "OVER_DAILY_CAP"
    WEIGHT_IMPLAUSIBLE = "WEIGHT_IMPLAUSIBLE"
    SCALE_MISMATCH = "SCALE_MISMATCH"
    SCALE_UNREADABLE = "SCALE_UNREADABLE"
    VELOCITY_COLLECTOR = "VELOCITY_COLLECTOR"
    VELOCITY_SHOP = "VELOCITY_SHOP"
    EXIF_TIME_SKEW = "EXIF_TIME_SKEW"
    EXIF_MISSING = "EXIF_MISSING"
    ANOMALY_HIGH = "ANOMALY_HIGH"
    UNKNOWN_SHARE_HIGH = "UNKNOWN_SHARE_HIGH"
    MODEL_ERROR = "MODEL_ERROR"
    CHECK_ERROR = "CHECK_ERROR"


_QUALITY = frozenset(
    {
        ReasonCode.QUALITY_BLUR,
        ReasonCode.QUALITY_DARK,
        ReasonCode.QUALITY_NO_MAT,
        ReasonCode.QUALITY_TOO_FEW_ITEMS,
    }
)
_BLOCK = frozenset({ReasonCode.DUP_EXACT, ReasonCode.DUP_NEAR})
_WARN = frozenset(
    {
        ReasonCode.GPS_MISSING,
        ReasonCode.EXIF_MISSING,
        ReasonCode.SCALE_UNREADABLE,
        ReasonCode.UNKNOWN_SHARE_HIGH,
    }
)


def severity_of(code: ReasonCode) -> Severity:
    """Return the severity of a code; anything not listed as softer or harder is a hold."""
    if code in _BLOCK:
        return Severity.BLOCK
    if code in _WARN:
        return Severity.WARN
    if code in _QUALITY:
        return Severity.QUALITY
    return Severity.HOLD
