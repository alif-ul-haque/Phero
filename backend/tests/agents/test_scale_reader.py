"""Numbers on the scale display are read, and everything else is ignored (ML-07, FR-VER-05)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, cast

import cv2
import numpy as np
import pytest

from phero.application.ports.ml import ImageRef
from phero.config import Settings
from phero.infrastructure.ai.models import open_scale_reader
from phero.infrastructure.ai.models.not_ready import NotReadyError, ScaleReaderNotReady
from phero.infrastructure.ai.models.ocr import TextLine, is_steep, line_height, straighten
from phero.infrastructure.ai.tools.scale import OcrScaleReader, as_number
from tests.fakes.storage import FakeObjectStorage

PHOTO = ImageRef("scale.png", "0" * 64)
MODELS = Path(os.environ.get("MODELS_DIR", "../ml/models")) / "brand-ocr"


class FakeText:
    """Returns the given lines and remembers how it was asked."""

    version = "ocr-fake"

    def __init__(self, *lines: TextLine) -> None:
        self._lines = lines
        self.upright: bool | None = None

    def lines(self, photo: Any, *, upright: bool = False) -> tuple[TextLine, ...]:
        self.upright = upright
        return self._lines


async def stored(photo: Any) -> FakeObjectStorage:
    storage = FakeObjectStorage()
    data = cv2.imencode(".png", photo)[1].tobytes()
    await storage.put("scale.png", data, "image/png")
    return storage


async def numbers(*lines: TextLine) -> tuple[str, ...]:
    text = FakeText(*lines)
    storage = await stored(np.zeros((300, 400, 3), np.uint8))
    reading = await OcrScaleReader(storage, cast(Any, text), conf_min=0.95).read(PHOTO)
    assert text.upright
    assert reading.model_version == "ocr-fake"
    return reading.numbers


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("2.450", "2.450"),
        ("2,45 kg", "2.45"),
        ("2450g", "2450"),
        ("1.2.3", ""),
        ("MAX 30kg", ""),
        ("-0.5", ""),
        ("২.৪৫", ""),
        ("kg", ""),
    ],
)
def test_only_clean_numbers_count(text: str, number: str) -> None:
    assert as_number(text) == number


async def test_unsure_readings_and_small_labels_are_left_out() -> None:
    assert await numbers(
        TextLine("2.450", 0.99, height=80),
        TextLine("1.700", 0.80, height=80),
        TextLine("3000", 0.99, height=20),
        TextLine("ACS", 0.99, height=78),
    ) == ("2.450",)


async def test_a_label_does_not_replace_an_unclear_display() -> None:
    lines = TextLine("2.4?0", 0.5, height=80), TextLine("3000", 0.99, height=20)
    assert await numbers(*lines) == ()


def test_a_line_is_cut_out_from_left_to_right() -> None:
    photo = np.zeros((100, 200, 3), np.uint8)
    photo[36:64, 100:155] = 255  # The right half of the line is white.
    corners = np.array([[50, 40], [150, 40], [150, 60], [50, 60]], np.float32)
    for start in range(4):
        line = straighten(photo, np.roll(corners, start, axis=0))
        assert line[:, :80].max() == 0 and line[:, -80:].min() == 255
    assert line_height(corners) == 20
    assert not is_steep(corners)
    assert is_steep(corners[:, ::-1])


async def test_without_the_model_files_nothing_is_invented(tmp_path: Path) -> None:
    reader = open_scale_reader(Settings(models_dir=str(tmp_path)), FakeObjectStorage())
    assert isinstance(reader, ScaleReaderNotReady)
    with pytest.raises(NotReadyError):
        await reader.read(PHOTO)


@pytest.mark.skipif(not (MODELS / "rec.onnx").is_file(), reason="needs the model files")
async def test_the_real_models_read_a_printed_number() -> None:
    photo = np.full((300, 600, 3), 235, np.uint8)
    cv2.putText(photo, "2.450", (90, 190), cv2.FONT_HERSHEY_DUPLEX, 4, (20, 20, 20), 8)
    settings = Settings(models_dir=str(MODELS.parent))
    reading = await open_scale_reader(settings, await stored(photo)).read(PHOTO)
    assert reading.numbers == ("2.450",)
