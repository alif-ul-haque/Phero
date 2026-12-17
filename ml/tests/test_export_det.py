"""Comparing the exported detector with the original (ML-03)."""

from pathlib import Path

import numpy as np
import pytest

from phero_ml.export_det import compare, side_of, square


def rows(*items: list[float]) -> np.ndarray:
    return np.array(items, dtype=np.float32).reshape(-1, 6)


def test_the_same_items_in_another_order_are_the_same() -> None:
    one, two = [10, 10, 50, 50, 0.9, 0], [100, 10, 150, 50, 0.8, 1]
    result = compare(rows(one, two), rows(two, one))
    assert result == {"items": 2, "unmatched": 0, "box_px": 0.0, "conf": 0.0}


def test_lost_new_and_renamed_items_are_counted() -> None:
    item = [10, 10, 50, 50, 0.9, 0]
    assert compare(rows(item), rows())["unmatched"] == 1
    assert compare(rows(), rows(item))["unmatched"] == 1
    assert compare(rows(item), rows([*item[:5], 3]))["unmatched"] == 2
    assert compare(rows(item), rows([60, 60, 90, 90, 0.9, 0]))["unmatched"] == 2


def test_differences_are_measured_and_noise_is_ignored() -> None:
    noise = [0, 0, 9, 9, 0.01, 4]
    result = compare(rows([10, 10, 50, 50, 0.9, 0]), rows([10, 12, 50, 50, 0.7, 0], noise))
    assert (result["unmatched"], result["box_px"]) == (0, 2.0)
    assert abs(result["conf"] - 0.2) < 1e-6


def test_a_photo_is_put_in_the_middle_of_a_grey_square() -> None:
    image = square(np.zeros((480, 640, 3), np.uint8), 640)
    assert image.shape == (1, 3, 640, 640)
    assert abs(float(image[0, 0, 79, 5]) - 114 / 255) < 1e-6
    assert image[0, 0, 80, 5] == 0


def test_the_photo_size_comes_from_the_training(tmp_path: Path) -> None:
    weights = tmp_path / "weights" / "best.pt"
    with pytest.raises(SystemExit, match="--imgsz"):
        side_of(weights)
    (tmp_path / "args.yaml").write_text("imgsz: 960\n")
    assert side_of(weights) == 960
