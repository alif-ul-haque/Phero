"""Immutable domain models for item detection classes and integrity checks."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from phero.domain.reason_codes import ReasonCode, Severity, severity_of
from phero.domain.values import EprCategory


class DetectorClass(StrEnum):
    """The six item classes of the unified label map (FR-VER-02)."""

    SACHET_PACKET = "sachet_packet"
    POLYTHENE_FILM = "polythene_film"
    PET_BOTTLE = "pet_bottle"
    CUP_CONTAINER = "cup_container"
    STRAW_CUTLERY = "straw_cutlery"
    OTHER_HARD = "other_hard"


# SRS Appendix B (FR-VER-03). Kept in step with ml/configs/labelmap.yaml by a test.
CLASS_EPR_CATEGORY: Mapping[DetectorClass, EprCategory] = MappingProxyType(
    {
        DetectorClass.SACHET_PACKET: EprCategory.FLEXIBLE,
        DetectorClass.POLYTHENE_FILM: EprCategory.FLEXIBLE,
        DetectorClass.PET_BOTTLE: EprCategory.RIGID,
        DetectorClass.CUP_CONTAINER: EprCategory.RIGID,
        DetectorClass.STRAW_CUTLERY: EprCategory.SINGLE_USE,
        DetectorClass.OTHER_HARD: EprCategory.RIGID,
    }
)


class BrandSource(StrEnum):
    """Which recogniser named the brand (FR-BRD-02)."""

    CLASSIFIER = "classifier"
    OCR = "ocr"
    KNN = "knn"
    UNKNOWN = "unknown"


class CheckOutcome(StrEnum):
    """Result of one check as stored in `integrity_checks.result`."""

    PASS = "pass"
    WARN = "warn"
    HOLD = "hold"
    BLOCK = "block"


_RAISED_OUTCOME: Mapping[Severity, CheckOutcome] = MappingProxyType(
    {
        Severity.WARN: CheckOutcome.WARN,
        Severity.HOLD: CheckOutcome.HOLD,
        Severity.BLOCK: CheckOutcome.BLOCK,
        # A quality failure that reaches the stored checks is one nobody could fix by a retake.
        Severity.QUALITY: CheckOutcome.HOLD,
    }
)


@dataclass(frozen=True, slots=True)
class CheckResult:
    """One explainable check: its code, outcome, measured value and threshold (FR-INT-09).

    Build it with `passed()` or `raised()`: a raised check always gets the severity fixed for
    its code, so a rule cannot hold on a warning-only code by mistake.
    """

    code: ReasonCode
    outcome: CheckOutcome
    value: str | None = None
    threshold: str | None = None
    matches: str | None = None  # Code of the earlier drop-off, for the duplicate checks.

    def __post_init__(self) -> None:
        allowed = (CheckOutcome.PASS, _RAISED_OUTCOME[severity_of(self.code)])
        if self.outcome not in allowed:
            raise ValueError(f"{self.code} cannot have outcome {self.outcome}")

    @classmethod
    def passed(
        cls, code: ReasonCode, *, value: object = None, threshold: object = None
    ) -> CheckResult:
        return cls(code, CheckOutcome.PASS, _text(value), _text(threshold))

    @classmethod
    def raised(
        cls,
        code: ReasonCode,
        *,
        value: object = None,
        threshold: object = None,
        matches: str | None = None,
    ) -> CheckResult:
        outcome = _RAISED_OUTCOME[severity_of(code)]
        return cls(code, outcome, _text(value), _text(threshold), matches)

    @property
    def is_raised(self) -> bool:
        return self.outcome is not CheckOutcome.PASS


def _text(value: object) -> str | None:
    return None if value is None else str(value)
