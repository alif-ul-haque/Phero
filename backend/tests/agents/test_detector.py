"""The plastic detector: photo in, items out (ML-03, FR-VER-02)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

from phero.application.ports.ml import ImageRef
from phero.config import Settings
from phero.domain.model.verification import DetectorClass
from phero.infrastructure.ai.models import open_detector
from phero.infrastructure.ai.models.detector import (
    DetectorModel,
    OnnxDetector,
    prepare,
    read_classes,
)
from phero.infrastructure.ai.models.not_ready import DetectorNotReady, NotReadyError
from tests.fakes.storage import FakeObjectStorage

CLASSES = tuple(DetectorClass)
PHOTO = ImageRef("mat.png", "0" * 64)


def photo_bytes(width: int, height: int) -> bytes:
    """Blue everywhere, with a red top left quarter."""
    photo = np.full((height, width, 3), (255, 0, 0), np.uint8)
    photo[: height // 2, : width // 2] = (0, 0, 255)
    ok, data = cv2.imencode(".png", photo)
    assert ok
    return data.tobytes()


async def detect(rows: list[list[float]], *, width: int = 640, height: int = 640) -> Any:
    """Runs the detector with a model that always answers `rows`."""
    storage = FakeObjectStorage()
    await storage.put(PHOTO.storage_key, photo_bytes(width, height), content_type="image/png")
    seen: list[Any] = []

    def run(photo: Any) -> Any:
        seen.append(photo)
        return np.array(rows, dtype=np.float32).reshape(-1, 6)

    model = DetectorModel(version="detector-test", side_px=640, classes=CLASSES, run=run)
    result = await OnnxDetector(storage, model, conf_min=0.25).detect(PHOTO)
    return result, seen[0]


async def test_boxes_are_moved_back_to_the_original_photo() -> None:
    # 1280 x 960 becomes 640 x 480, with 80 grey pixels above and below.
    result, seen = await detect([[0, 80, 320, 320, 0.9, 2]], width=1280, height=960)

    (item,) = result.items
    assert item.cls is DetectorClass.PET_BOTTLE
    assert item.conf == pytest.approx(0.9)
    assert (item.box.x1, item.box.y1, item.box.x2, item.box.y2) == (0.0, 0.0, 0.5, 0.5)
    assert result.model_version == "detector-test"
    assert seen.shape == (1, 3, 640, 640)
    assert seen[0, :, 10, 10] == pytest.approx([114 / 255] * 3)  # the grey border
    assert seen[0, :, 100, 10] == pytest.approx([1, 0, 0])  # red comes first


async def test_an_upright_photo_has_its_border_left_and_right() -> None:
    result, _ = await detect([[80, 0, 560, 640, 0.9, 0]], width=960, height=1280)
    (item,) = result.items
    assert (item.box.x1, item.box.y1, item.box.x2, item.box.y2) == (0.0, 0.0, 1.0, 1.0)


async def test_weak_items_and_boxes_in_the_border_are_left_out() -> None:
    rows = [
        [10, 100, 50, 200, 0.30, 1],
        [10, 100, 50, 200, 0.24, 1],  # too unsure
        [10, 10, 50, 60, 0.90, 1],  # in the grey border
        [-5, 70, 700, 200, 0.80, 5],  # partly outside
    ]
    result, _ = await detect(rows, width=1280, height=960)
    assert [(item.cls.value, round(item.conf, 2)) for item in result.items] == [
        ("other_hard", 0.8),
        ("polythene_film", 0.3),
    ]
    box = result.items[0].box
    assert (box.x1, box.y1, box.x2) == (0.0, 0.0, 1.0)


async def test_an_empty_mat_has_no_items() -> None:
    assert (await detect([]))[0].items == ()


@pytest.mark.parametrize(("width", "height"), [(641, 333), (1600, 1199), (90, 1600), (37, 41)])
def test_every_photo_shape_fits(width: int, height: int) -> None:
    prepared, scale, left, top = prepare(np.zeros((height, width, 3), np.uint8), 640)
    assert prepared.shape == (1, 3, 640, 640)
    assert left >= 0 and left + width * scale <= 640.6
    assert top >= 0 and top + height * scale <= 640.6


def test_only_our_six_classes_are_accepted() -> None:
    ours = {number: cls.value for number, cls in enumerate(CLASSES)}
    assert read_classes(str(ours)) == CLASSES
    other_order = dict(enumerate(reversed(ours.values())))
    assert read_classes(str(other_order)) == tuple(reversed(CLASSES))
    for names in ("", "person", "{0: 'person'}", str(dict(list(ours.items())[:5])), "__import__"):
        with pytest.raises(ValueError, match="The detector"):
            read_classes(names)


async def test_without_a_good_model_file_every_dropoff_is_held(tmp_path: Path) -> None:
    settings = Settings(models_dir=str(tmp_path))
    detector = open_detector(settings, FakeObjectStorage())
    assert isinstance(detector, DetectorNotReady)
    with pytest.raises(NotReadyError):
        await detector.detect(PHOTO)

    (tmp_path / "detector").mkdir()
    (tmp_path / "detector" / "model.onnx").write_bytes(b"broken")
    assert isinstance(open_detector(settings, FakeObjectStorage()), DetectorNotReady)


async def test_the_installed_model_runs(tmp_path: Path) -> None:
    """Needs the real file: `MODELS_DIR`, or ml/models in this repository."""
    folder = os.environ.get("MODELS_DIR") or Path(__file__).resolve().parents[3] / "ml" / "models"
    if not (Path(folder) / "detector" / "model.onnx").is_file():
        pytest.skip("The detector is not downloaded")
    storage = FakeObjectStorage()
    await storage.put(PHOTO.storage_key, photo_bytes(800, 600), content_type="image/png")
    detector = open_detector(Settings(models_dir=str(folder)), storage)
    result = await detector.detect(PHOTO)
    assert result.model_version.startswith("detector-")
    assert result == await detector.detect(PHOTO)
