"""AI ports: what the drop-off agent needs from models and checks (buildplan §3.7, AG-01).

All ports are async because their adapters read photos from object storage or rows from the
database first. CPU-heavy inference inside an adapter belongs in `asyncio.to_thread`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from phero.domain.model.verification import BrandSource, CheckResult, DetectorClass
from phero.domain.reason_codes import ReasonCode
from phero.domain.services.attribution import WeightTable
from phero.domain.values import GeoPoint, Kg


@dataclass(frozen=True, slots=True)
class ImageRef:
    """Pointer to a stored photo. Bytes never travel through agent state or checkpoints."""

    storage_key: str
    sha256: str


@dataclass(frozen=True, slots=True)
class Box:
    """Bounding box with corners normalised to 0..1 of the image width and height."""

    x1: float
    y1: float
    x2: float
    y2: float

    def __post_init__(self) -> None:
        if not (0.0 <= self.x1 < self.x2 <= 1.0 and 0.0 <= self.y1 < self.y2 <= 1.0):
            raise ValueError("Box corners must satisfy 0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1")


@dataclass(frozen=True, slots=True)
class QualityResult:
    """Outcome of the photo quality gate (FR-VER-01)."""

    ok: bool
    codes: tuple[ReasonCode, ...] = ()
    # Measured values, kept in the step log so the limits can be tuned on real photos.
    sharpness: float | None = None
    brightness: float | None = None
    mat_found: bool | None = None

    def __post_init__(self) -> None:
        if self.ok == bool(self.codes):
            raise ValueError("A failed photo needs at least one code and a good one needs none")


@dataclass(frozen=True, slots=True)
class Detection:
    """One item found on the mat (FR-VER-02)."""

    cls: DetectorClass
    conf: float
    box: Box


@dataclass(frozen=True, slots=True)
class DetectionResult:
    """All items found, with the model version that found them (FR-VER-04, AI-07)."""

    items: tuple[Detection, ...]
    model_version: str


@dataclass(frozen=True, slots=True)
class BrandPrediction:
    """Brand of one detected item; `brand_id is None` means unknown, never a guess (AI-10)."""

    brand_id: UUID | None
    conf: float
    source: BrandSource

    def __post_init__(self) -> None:
        if (self.brand_id is None) != (self.source is BrandSource.UNKNOWN):
            raise ValueError("An unknown brand must have source 'unknown', and only then")


@dataclass(frozen=True, slots=True)
class BrandResult:
    """One prediction per detection, in the same order."""

    predictions: tuple[BrandPrediction, ...]
    model_version: str


@dataclass(frozen=True, slots=True)
class IntegrityContext:
    """Everything the integrity checks may look at for one drop-off."""

    dropoff_id: UUID
    shop_id: UUID
    collector_id: UUID
    typed_kg: Kg
    mat_image: ImageRef
    scale_image: ImageRef | None
    gps: GeoPoint | None
    received_at: datetime
    exif_taken_at: datetime | None
    items_on_mat: int


@dataclass(frozen=True, slots=True)
class IntegrityReport:
    """Every check that ran, passed ones included, so admins see the full evidence."""

    checks: tuple[CheckResult, ...]
    anomaly_score: float | None = None
    photo_hash: int | None = None
    gps_distance_m: float | None = None


@dataclass(frozen=True, slots=True)
class ScaleReading:
    """Numbers that were clearly read on the scale, such as `2.45`, or `245` without its point."""

    numbers: tuple[str, ...]
    model_version: str


class QualityGate(Protocol):
    """Decides whether a mat photo is good enough to analyse."""

    async def assess(self, image: ImageRef) -> QualityResult: ...


class Detector(Protocol):
    """Finds and classifies the items on the mat."""

    async def detect(self, image: ImageRef) -> DetectionResult: ...


class BrandRecognizer(Protocol):
    """Names the brand of each detected item: classifier, then OCR, then unknown."""

    async def recognize(self, image: ImageRef, items: Sequence[Detection]) -> BrandResult: ...


class ScaleReader(Protocol):
    """Reads the display in the scale photo. It may well find nothing."""

    async def read(self, image: ImageRef) -> ScaleReading: ...


class WeightTableSource(Protocol):
    """Provides the current unit weights of all SKUs."""

    async def load(self) -> WeightTable: ...


class IntegrityChecker(Protocol):
    """Runs the fraud checks. It only reads; it never changes anything."""

    async def check(self, ctx: IntegrityContext) -> IntegrityReport: ...
