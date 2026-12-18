"""The brand model: pack in, brand or "unknown" out (ML-04, FR-BRD-01, AI-10)."""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import cv2
import numpy as np
import pytest

from phero.application.ports.ml import Box, BrandPrediction, BrandResult, Detection, ImageRef
from phero.config import Settings
from phero.domain.model.verification import BrandSource, DetectorClass
from phero.infrastructure.ai.models import open_brand_recognizer
from phero.infrastructure.ai.models.brand import (
    UNKNOWN,
    BrandModel,
    OnnxBrandClassifier,
    cut_out,
    open_brand_model,
    prepare,
    read_notes,
)
from phero.infrastructure.ai.models.not_ready import BrandRecognizerNotReady
from phero.infrastructure.ai.tools.brands import BrandSteps
from tests.fakes.storage import FakeObjectStorage

PRAN, LAYS = UUID(int=1), UUID(int=2)
CLASSES = ("other", "lays", "pran")
PHOTO = ImageRef("mat.png", "0" * 64)


class Ids:
    def __init__(self, **ids: UUID) -> None:
        self._ids = ids

    async def load(self) -> Mapping[str, UUID]:
        return self._ids


def item(
    x1: float, y1: float, x2: float, y2: float, cls: DetectorClass = DetectorClass.SACHET_PACKET
) -> Detection:
    return Detection(cls, 0.9, Box(x1, y1, x2, y2))


async def stored_photo() -> FakeObjectStorage:
    ok, data = cv2.imencode(".png", np.zeros((1000, 1000, 3), np.uint8))
    assert ok
    storage = FakeObjectStorage()
    await storage.put(PHOTO.storage_key, data.tobytes(), content_type="image/png")
    return storage


async def name(
    items: Sequence[Detection],
    rows: list[list[float]],
    ids: Ids | None = None,
    temperature: float = 1.0,
) -> tuple[BrandResult, list[int]]:
    """Runs the recogniser with a model that answers `rows`, and counts the packs it saw."""
    left, seen = list(rows), []

    def run(packs: Any) -> Any:
        seen.append(len(packs))
        return np.array([left.pop(0) for _ in packs], np.float32)

    model = BrandModel("brand-test", 224, CLASSES, temperature, run)
    known = ids or Ids(lays=LAYS, pran=PRAN)
    classifier = OnnxBrandClassifier(await stored_photo(), model, known, conf_min=0.7)
    return await classifier.recognize(PHOTO, items), seen


SURE_LAYS, SURE_PRAN, SURE_OTHER = [0, 5, 0], [0, 0, 5], [5, 0, 0]


async def test_every_pack_gets_its_own_brand() -> None:
    items = [item(0, 0, 0.2, 0.2), item(0.5, 0.5, 0.9, 0.9)]
    result, _ = await name(items, [SURE_PRAN, SURE_LAYS])
    assert [p.brand_id for p in result.predictions] == [PRAN, LAYS]
    assert all(p.source is BrandSource.CLASSIFIER for p in result.predictions)
    assert result.predictions[0].conf == pytest.approx(0.9866, abs=1e-3)
    assert result.model_version == "brand-test"


async def test_an_unsure_answer_or_another_brand_stays_unknown() -> None:
    items = [item(0, 0, 0.2, 0.2)] * 2
    result, _ = await name(items, [[0, 1, 0.9], SURE_OTHER])
    assert result.predictions == (UNKNOWN, UNKNOWN)


async def test_the_temperature_makes_the_model_less_sure() -> None:
    result, _ = await name([item(0, 0, 0.2, 0.2)], [SURE_LAYS], temperature=4.0)
    assert result.predictions == (UNKNOWN,)


async def test_a_brand_that_does_not_take_part_is_not_credited() -> None:
    items = [item(0, 0, 0.2, 0.2)] * 2
    result, _ = await name(items, [SURE_LAYS, SURE_PRAN], Ids(pran=PRAN))
    assert [p.brand_id for p in result.predictions] == [None, PRAN]
    result, seen = await name(items, [], Ids(rin=UUID(int=9)))
    assert result.predictions == (UNKNOWN, UNKNOWN)
    assert seen == []  # It knows none of the brands, so it does not even look.


async def test_bottles_and_tiny_items_are_not_guessed() -> None:
    items = [
        item(0, 0, 0.5, 0.5, DetectorClass.PET_BOTTLE),
        item(0, 0, 0.01, 0.01),
        item(0, 0, 0.5, 0.5),
    ]
    result, seen = await name(items, [SURE_LAYS])
    assert [p.brand_id for p in result.predictions] == [None, None, LAYS]
    assert seen == [1]


async def test_a_full_mat_is_looked_at_in_small_groups() -> None:
    result, seen = await name([item(0, 0, 0.2, 0.2)] * 40, [SURE_LAYS] * 40)
    assert seen == [16, 16, 8]
    assert all(p.brand_id == LAYS for p in result.predictions)


def test_a_pack_keeps_its_shape_and_gets_a_border() -> None:
    photo = np.zeros((100, 200, 3), np.uint8)
    assert cut_out(photo, Box(0.25, 0.25, 0.75, 0.75)).shape == (54, 108, 3)
    assert cut_out(photo, Box(0, 0, 1, 1)).shape == (100, 200, 3)
    prepared = prepare(np.full((50, 100, 3), 255, np.uint8), 224)
    assert prepared.shape == (3, 224, 224)
    white = prepared[0] > 2
    assert white.sum() == 112 * 224
    assert white[56:168].all()


def test_a_file_must_say_which_brands_it_knows() -> None:
    good = {"classes": '["other", "lays"]', "temperature": "1.5"}
    assert read_notes(good) == (("other", "lays"), 1.5)
    for change in (
        {"classes": '["lays"]'},
        {"classes": '["other", "lays", "lays"]'},
        {"classes": "no list"},
        {"temperature": "0"},
        {"temperature": "warm"},
    ):
        with pytest.raises(ValueError):
            read_notes(good | change)
    with pytest.raises(ValueError):
        read_notes({})


class Step:
    """Names the packs it knows by their left edge."""

    def __init__(self, version: str, known: dict[float, UUID], *, broken: bool = False) -> None:
        self._version, self._known, self._broken = version, known, broken
        self.asked: list[float] = []

    async def recognize(self, image: ImageRef, items: Sequence[Detection]) -> BrandResult:
        self.asked += [i.box.x1 for i in items]
        if self._broken:
            raise RuntimeError("broken")
        found = [self._known.get(i.box.x1) for i in items]
        return BrandResult(
            tuple(BrandPrediction(b, 0.9, BrandSource.OCR) if b else UNKNOWN for b in found),
            self._version,
        )


ITEMS = [item(0.1, 0, 1, 1), item(0.2, 0, 1, 1), item(0.3, 0, 1, 1)]


async def test_the_second_step_gets_only_what_is_left() -> None:
    first, second = Step("one", {0.2: PRAN}), Step("two", {0.3: LAYS, 0.2: LAYS})
    result = await BrandSteps([first, second]).recognize(PHOTO, ITEMS)
    assert [p.brand_id for p in result.predictions] == [None, PRAN, LAYS]
    assert second.asked == [0.1, 0.3]
    assert result.model_version == "one+two"


async def test_nothing_left_means_no_second_step() -> None:
    first, second = Step("one", {0.1: PRAN, 0.2: PRAN, 0.3: PRAN}), Step("two", {})
    result = await BrandSteps([first, second]).recognize(PHOTO, ITEMS)
    assert result.model_version == "one"
    assert second.asked == []


async def test_one_broken_step_does_not_stop_the_other() -> None:
    good, bad = Step("good", {0.1: PRAN}), Step("bad", {}, broken=True)
    for steps in ([bad, good], [good, bad]):
        result = await BrandSteps(steps).recognize(PHOTO, ITEMS)
        assert [p.brand_id for p in result.predictions] == [PRAN, None, None]
        assert result.model_version == "good"
    with pytest.raises(RuntimeError):
        await BrandSteps([bad]).recognize(PHOTO, ITEMS)


def test_a_broken_model_file_is_not_used(tmp_path: Path) -> None:
    (tmp_path / "brand").mkdir()
    (tmp_path / "brand" / "model.onnx").write_bytes(b"broken")
    found = open_brand_recognizer(
        Settings(models_dir=str(tmp_path)), FakeObjectStorage(), cast(Any, None)
    )
    assert isinstance(found, BrandRecognizerNotReady)


def test_the_installed_model_can_be_opened() -> None:
    """Needs the real file: `MODELS_DIR`, or ml/models in this repository."""
    models = os.environ.get("MODELS_DIR") or Path(__file__).resolve().parents[3] / "ml" / "models"
    file = Path(models) / "brand" / "model.onnx"
    if not file.is_file():
        pytest.skip("The brand model is not downloaded")
    model = open_brand_model(file, threads=2)
    assert "pran" in model.classes
    rows = model.run(np.zeros((3, 3, model.side_px, model.side_px), np.float32))
    assert rows.shape == (3, len(model.classes))
