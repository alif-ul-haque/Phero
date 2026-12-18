"""The demo pictures of the website: the app must find the mat and read the scale digits."""

import json

import numpy as np
import pytest
from phero.infrastructure.ai.tools.mat import find_mat

from phero_ml.demo_photos import SIZE, WEIGHTS, WRONG_KG, Camera, draw_mat, draw_scale, shoot
from phero_ml.paths import REPO

DEMO = REPO / "mockup" / "public" / "demo"


@pytest.mark.parametrize("camera", [Camera(1), Camera(101, tilt=0.02, light=0.86)])
def test_the_app_finds_the_whole_mat(camera: Camera) -> None:
    photo = shoot(draw_mat(), camera)
    assert photo.shape == (SIZE[1], SIZE[0], 3)
    assert find_mat(photo) is not None


def test_every_scale_shows_its_own_number() -> None:
    photos = [draw_scale(kg) for kg in WEIGHTS]
    assert len(set(WEIGHTS)) == len(WEIGHTS)
    assert all(not np.array_equal(a, b) for a, b in zip(photos, photos[1:], strict=False))


def test_the_list_for_the_website_fits_the_files() -> None:
    sets = json.loads((DEMO / "sets.json").read_text(encoding="utf-8"))
    for row in sets:
        for name in ("mat", "scale", "retake"):
            assert name not in row or (DEMO / row[name]).is_file()
        assert row["kg"] == WRONG_KG if row["kind"] == "weight" else row["kg"] in WEIGHTS
    assert {row["kind"] for row in sets} == {"clean", "again", "weight", "blurred"}
