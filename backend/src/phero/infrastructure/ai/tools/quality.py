"""Photo quality gate: is the mat photo sharp and bright enough to analyse? (FR-VER-01)"""

from __future__ import annotations

import asyncio

import cv2

from phero.application.ports.ml import ImageRef, QualityResult
from phero.application.ports.storage import ObjectStorage
from phero.domain.reason_codes import ReasonCode
from phero.infrastructure.ai.tools.mat import decode_photo, find_mat

_LONG_SIDE_PX = 1024


class OpenCvQualityGate:
    """Rejects dark and blurred photos and, when `mat_required`, photos without the whole mat.

    - Brightness is the mean grey value, from 0 (black) to 255 (white).
    - Sharpness is the variance of the Laplacian: sharp edges give a high number.
    """

    def __init__(
        self,
        storage: ObjectStorage,
        *,
        sharpness_min: float,
        brightness_min: float,
        mat_required: bool,
    ) -> None:
        self._storage = storage
        self._sharpness_min = sharpness_min
        self._brightness_min = brightness_min
        self._mat_required = mat_required

    async def assess(self, image: ImageRef) -> QualityResult:
        data = await self._storage.get(image.storage_key)
        sharpness, brightness, mat_found = await asyncio.to_thread(_measure, data)

        codes: tuple[ReasonCode, ...] = ()
        if brightness < self._brightness_min:
            # Dark photos also look blurred, so only the real cause is reported.
            codes = (ReasonCode.QUALITY_DARK,)
        elif sharpness < self._sharpness_min:
            codes = (ReasonCode.QUALITY_BLUR,)
        elif self._mat_required and not mat_found:
            codes = (ReasonCode.QUALITY_NO_MAT,)
        return QualityResult(
            ok=not codes,
            codes=codes,
            sharpness=round(sharpness, 1),
            brightness=round(brightness, 1),
            mat_found=mat_found,
        )


def _measure(data: bytes) -> tuple[float, float, bool]:
    photo = decode_photo(data)
    grey = cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY)
    scale = _LONG_SIDE_PX / max(grey.shape)
    if scale < 1:
        grey = cv2.resize(grey, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    sharpness = float(cv2.Laplacian(grey, cv2.CV_64F).var())
    return sharpness, float(grey.mean()), find_mat(photo) is not None
