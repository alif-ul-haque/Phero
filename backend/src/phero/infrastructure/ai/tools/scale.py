"""Reads the numbers on the display of a shop scale (ML-07, FR-VER-05).

It uses the text models of the brand reader. They were made for printed text, not for block digits,
so only very sure readings count, and the rules in `domain/services/scale.py` stay careful.
"""

from __future__ import annotations

import asyncio
import re

import cv2

from phero.application.ports.ml import ImageRef, ScaleReading
from phero.application.ports.storage import ObjectStorage
from phero.infrastructure.ai.models.ocr import TextReader
from phero.infrastructure.ai.tools.mat import decode_photo

_SIDE_PX = 736
# A little blur closes the gaps between the bars of a block digit.
_BLUR = 1.5
# The display is the largest text in the photo. Smaller numbers are labels on the scale.
_HEIGHT_MIN = 0.7
_UNIT = re.compile(r"(kg|g)$", re.IGNORECASE)


class OcrScaleReader:
    """Gives the large numbers in a scale photo, without deciding what they mean."""

    def __init__(self, storage: ObjectStorage, reader: TextReader, *, conf_min: float) -> None:
        self._storage = storage
        self._reader = reader
        self._conf_min = conf_min

    async def read(self, image: ImageRef) -> ScaleReading:
        data = await self._storage.get(image.storage_key)
        numbers = await asyncio.to_thread(self._read, data)
        return ScaleReading(numbers=numbers, model_version=self._reader.version)

    def _read(self, data: bytes) -> tuple[str, ...]:
        photo = decode_photo(data)
        scale = _SIDE_PX / max(photo.shape[:2])
        way = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
        photo = cv2.resize(photo, None, fx=scale, fy=scale, interpolation=way)
        photo = cv2.GaussianBlur(photo, (0, 0), _BLUR)
        lines = self._reader.lines(photo, upright=True)
        tallest = max((line.height for line in lines), default=0.0)
        return tuple(
            text
            for line in lines
            if line.conf >= self._conf_min and line.height >= _HEIGHT_MIN * tallest
            if (text := as_number(line.text))
        )


def as_number(text: str) -> str:
    """`2,45 kg` becomes `2.45`. Anything that is not only a number becomes an empty text."""
    text = _UNIT.sub("", text.replace(" ", "").replace(",", "."))
    return text if text.isascii() and text.replace(".", "", 1).isdigit() else ""
