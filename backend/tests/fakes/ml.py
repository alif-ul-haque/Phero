"""Scripted fakes for the AI ports. They count calls so tests can prove a step did not re-run."""

from __future__ import annotations

from collections.abc import Sequence

from phero.application.ports.ml import (
    BrandPrediction,
    BrandResult,
    Detection,
    DetectionResult,
    ImageRef,
    IntegrityContext,
    IntegrityReport,
    QualityResult,
    ScaleReading,
)
from phero.domain.services.attribution import WeightTable


class FakeQualityGate:
    """Returns the given results in order and repeats the last one."""

    def __init__(self, *results: QualityResult) -> None:
        self._results = list(results) or [QualityResult(ok=True)]
        self.images: list[ImageRef] = []

    async def assess(self, image: ImageRef) -> QualityResult:
        self.images.append(image)
        return self._results[min(len(self.images), len(self._results)) - 1]


class FakeDetector:
    def __init__(self, items: Sequence[Detection] = (), *, error: Exception | None = None) -> None:
        self._items = tuple(items)
        self._error = error
        self.calls = 0

    async def detect(self, image: ImageRef) -> DetectionResult:
        self.calls += 1
        if self._error is not None:
            raise self._error
        return DetectionResult(items=self._items, model_version="fake-detector-1")


class FakeBrandRecognizer:
    def __init__(
        self, predictions: Sequence[BrandPrediction] = (), *, error: Exception | None = None
    ) -> None:
        self._predictions = tuple(predictions)
        self._error = error
        self.calls = 0

    async def recognize(self, image: ImageRef, items: Sequence[Detection]) -> BrandResult:
        self.calls += 1
        if self._error is not None:
            raise self._error
        return BrandResult(predictions=self._predictions, model_version="fake-brand-1")


class FakeScaleReader:
    def __init__(self, *numbers: str, error: Exception | None = None) -> None:
        self._numbers = numbers
        self._error = error

    async def read(self, image: ImageRef) -> ScaleReading:
        if self._error is not None:
            raise self._error
        return ScaleReading(numbers=self._numbers, model_version="fake-scale-1")


class FakeWeightTableSource:
    def __init__(self, table: WeightTable, *, error: Exception | None = None) -> None:
        self._table = table
        self._error = error

    async def load(self) -> WeightTable:
        if self._error is not None:
            raise self._error
        return self._table


class FakeIntegrityChecker:
    def __init__(
        self, report: IntegrityReport | None = None, *, error: Exception | None = None
    ) -> None:
        self._report = report or IntegrityReport(checks=())
        self._error = error
        self.contexts: list[IntegrityContext] = []

    async def check(self, ctx: IntegrityContext) -> IntegrityReport:
        self.contexts.append(ctx)
        if self._error is not None:
            raise self._error
        return self._report
