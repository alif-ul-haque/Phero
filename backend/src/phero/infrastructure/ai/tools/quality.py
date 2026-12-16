"""Photo quality gate: is the mat photo sharp and bright enough to analyse? (FR-VER-01)"""

from __future__ import annotations

import asyncio

import cv2
import numpy as np

from phero.application.ports.ml import ImageRef, QualityResult
from phero.application.ports.storage import ObjectStorage
from phero.domain.reason_codes import ReasonCode

_LONG_SIDE_PX = 1024


class OpenCvQualityGate:
    """Rejects dark and blurred photos. Finding the mat itself comes with rectification (ML-06).

    - Brightness is the mean grey value, from 0 (black) to 255 (white).
    - Sharpness is the variance of the Laplacian: sharp edges give a high number.
    """

    def __init__(
        self, storage: ObjectStorage, *, sharpness_min: float, brightness_min: float
    ) -> None:
        self._storage = storage
        self._sharpness_min = sharpness_min
        self._brightness_min = brightness_min

    async def assess(self, image: ImageRef) -> QualityResult:
        data = await self._storage.get(image.storage_key)
        sharpness, brightness = await asyncio.to_thread(_measure, data)

        codes: tuple[ReasonCode, ...] = ()
        if brightness < self._brightness_min:
            # Dark photos also look blurred, so only the real cause is reported.
            codes = (ReasonCode.QUALITY_DARK,)
        elif sharpness < self._sharpness_min:
            codes = (ReasonCode.QUALITY_BLUR,)
        return QualityResult(
            ok=not codes,
            codes=codes,
            sharpness=round(sharpness, 1),
            brightness=round(brightness, 1),
        )


def _measure(data: bytes) -> tuple[float, float]:
    grey = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
    if grey is None:
        raise ValueError("The photo could not be decoded")
    # One common size, so the same limit fits every phone camera.
    scale = _LONG_SIDE_PX / max(grey.shape)
    if scale < 1:
        grey = cv2.resize(grey, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    sharpness = float(cv2.Laplacian(grey, cv2.CV_64F).var())
    return sharpness, float(grey.mean())
