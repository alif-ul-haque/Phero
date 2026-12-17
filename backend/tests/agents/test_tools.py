"""Photo quality gate and unit weights (AG-02, FR-VER-01)."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml

from phero.application.ports.ml import ImageRef, QualityResult
from phero.config import Settings
from phero.domain.reason_codes import ReasonCode
from phero.infrastructure.ai.tools.quality import OpenCvQualityGate
from phero.infrastructure.ai.tools.weights import FALLBACK_WEIGHT_G
from tests.agents.photos import Photo, jpeg, mat_photo, photograph, pile
from tests.fakes.storage import FakeObjectStorage


async def _assess(photo: Photo) -> QualityResult:
    storage, settings = FakeObjectStorage(), Settings(app_env="test")
    await storage.put("mat.jpg", jpeg(photo), "image/jpeg")
    gate = OpenCvQualityGate(
        storage,
        sharpness_min=settings.quality_sharpness_min,
        brightness_min=settings.quality_brightness_min,
        mat_required=settings.mat_required,
    )
    return await gate.assess(ImageRef("mat.jpg", "a" * 64))


@pytest.mark.parametrize("width", [800, 1600, 4000])
async def test_sharp_bright_photo_passes_at_any_size(width: int) -> None:
    assert (await _assess(mat_photo(width))).ok


async def test_blurred_photo_is_rejected_with_the_measured_value() -> None:
    result = await _assess(cv2.GaussianBlur(mat_photo(), (0, 0), 12))
    assert result.codes == (ReasonCode.QUALITY_BLUR,)
    assert result.sharpness is not None


async def test_dark_photo_is_reported_as_dark_not_as_blurred() -> None:
    result = await _assess((mat_photo() * 0.12).astype(np.uint8))
    assert result.codes == (ReasonCode.QUALITY_DARK,)


async def test_missing_mat_asks_for_a_new_photo_only_when_required() -> None:
    close_up, whole_mat = jpeg(mat_photo()), jpeg(photograph(pile(1), shot=1))
    storage = FakeObjectStorage()
    await storage.put("close_up.jpg", close_up, "image/jpeg")
    await storage.put("whole_mat.jpg", whole_mat, "image/jpeg")

    async def assess(key: str, *, mat_required: bool) -> QualityResult:
        gate = OpenCvQualityGate(
            storage, sharpness_min=1, brightness_min=1, mat_required=mat_required
        )
        return await gate.assess(ImageRef(key, "a" * 64))

    assert (await assess("close_up.jpg", mat_required=True)).codes == (ReasonCode.QUALITY_NO_MAT,)
    relaxed = await assess("close_up.jpg", mat_required=False)
    assert relaxed.ok and relaxed.mat_found is False
    found = await assess("whole_mat.jpg", mat_required=True)
    assert found.ok and found.mat_found


async def test_broken_file_is_an_error_not_a_good_photo() -> None:
    storage = FakeObjectStorage()
    await storage.put("mat.jpg", b"not a photo", "image/jpeg")
    gate = OpenCvQualityGate(storage, sharpness_min=1, brightness_min=1, mat_required=True)
    with pytest.raises(ValueError, match="decoded"):
        await gate.assess(ImageRef("mat.jpg", "a" * 64))


def test_fallback_weights_match_the_label_map() -> None:
    label_map = Path(__file__).parents[3] / "ml" / "configs" / "labelmap.yaml"
    classes = yaml.safe_load(label_map.read_text(encoding="utf-8"))["classes"]
    expected = {c["name"]: c["fallback_unit_weight_g"] for c in classes}
    assert {cls.value: str(grams) for cls, grams in FALLBACK_WEIGHT_G.items()} == expected
