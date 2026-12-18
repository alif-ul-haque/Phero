"""Names the brand of each item (FR-BRD-01, FR-BRD-02).

`BrandSteps` asks the trained brand model first (ML-04). Items that it is not sure about go to
`OcrBrandRecognizer`, which reads the text on the pack (ML-05).

Reading is slow, so there is a time limit for each photo. The largest items are read first, and
what is left when the time is over stays "unknown".
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

import cv2
import numpy as np
import structlog

from phero.application.ports.ml import (
    Box,
    BrandPrediction,
    BrandRecognizer,
    BrandResult,
    Detection,
    ImageRef,
)
from phero.application.ports.storage import ObjectStorage
from phero.domain.model.verification import BrandSource
from phero.infrastructure.ai.tools.brand_names import Spelling, find_brand

if TYPE_CHECKING:  # The model library loads only when the model is there.
    from phero.infrastructure.ai.models.ocr import TextReader

_logger = structlog.get_logger(__name__)

UNKNOWN = BrandPrediction(brand_id=None, conf=0.0, source=BrandSource.UNKNOWN)
# Smaller items have no readable text.
_MIN_SIDE_PX = 48


@dataclass(frozen=True, slots=True)
class OcrLimits:
    match_min: float
    conf_min: float
    budget_s: float


class BrandNames(Protocol):
    async def load(self) -> list[Spelling]: ...


class BrandSteps:
    """Asks several recognisers in turn. Each one gets only what the ones before left unknown."""

    def __init__(self, steps: Sequence[BrandRecognizer]) -> None:
        self._steps = tuple(steps)

    async def recognize(self, image: ImageRef, items: Sequence[Detection]) -> BrandResult:
        predictions = [UNKNOWN] * len(items)
        versions: list[str] = []
        failure: Exception | None = None
        for step in self._steps:
            left = [i for i, found in enumerate(predictions) if found.brand_id is None]
            if not left:
                break
            try:
                result = await step.recognize(image, [items[i] for i in left])
                answers = list(zip(left, result.predictions, strict=True))
            except Exception as exc:
                # The next step may still know the brand.
                _logger.warning("brand_step_failed", step=type(step).__name__, error=str(exc))
                failure = exc
                continue
            versions.append(result.model_version)
            for index, prediction in answers:
                predictions[index] = prediction
        if failure and not versions:
            raise failure
        return BrandResult(tuple(predictions), "+".join(versions))


class OcrBrandRecognizer:
    def __init__(
        self,
        storage: ObjectStorage,
        reader: TextReader,
        names: BrandNames,
        *,
        limits: OcrLimits,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._storage = storage
        self._reader = reader
        self._names = names
        self._limits = limits
        self._clock = clock

    async def recognize(self, image: ImageRef, items: Sequence[Detection]) -> BrandResult:
        known = await self._names.load()
        predictions = [UNKNOWN] * len(items)
        if known and items:
            data = await self._storage.get(image.storage_key)
            predictions = await asyncio.to_thread(self._read_all, data, items, known)
        return BrandResult(tuple(predictions), self._reader.version)

    def _read_all(
        self, data: bytes, items: Sequence[Detection], known: Sequence[Spelling]
    ) -> list[BrandPrediction]:
        end = self._clock() + self._limits.budget_s
        # In full size: small letters matter here.
        photo = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if photo is None:
            raise ValueError("The photo could not be decoded")
        predictions = [UNKNOWN] * len(items)
        for index in sorted(range(len(items)), key=lambda i: -_area(items[i].box)):
            if self._clock() >= end:
                break
            box = items[index].box
            height, width = photo.shape[:2]
            pack = photo[
                int(box.y1 * height) : round(box.y2 * height),
                int(box.x1 * width) : round(box.x2 * width),
            ]
            if min(pack.shape[:2]) < _MIN_SIDE_PX:
                continue
            found = find_brand(
                self._reader.lines(pack),
                known,
                match_min=self._limits.match_min,
                conf_min=self._limits.conf_min,
            )
            if found:
                predictions[index] = BrandPrediction(found[0], found[1], BrandSource.OCR)
        return predictions


def _area(box: Box) -> float:
    return (box.x2 - box.x1) * (box.y2 - box.y1)
