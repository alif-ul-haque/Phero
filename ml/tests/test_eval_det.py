"""The scorer of the detector counts right, wrong, missed and invented items."""

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("phero", reason="needs the backend environment")
pytest.importorskip("onnxruntime")


def load() -> Any:
    file = Path(__file__).resolve().parents[1] / "eval" / "eval_det.py"
    spec = importlib.util.spec_from_file_location("eval_det", file)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["eval_det"] = module  # dataclasses look their module up
    spec.loader.exec_module(module)
    return module


ev = load()
LEFT, RIGHT = (0.0, 0.0, 0.4, 0.4), (0.6, 0.6, 1.0, 1.0)


def photo(truth: list[Any], found: list[Any]) -> Any:
    return ev.Photo("set", tuple(truth), tuple(found))


def test_overlap() -> None:
    assert ev.overlap(LEFT, LEFT) == pytest.approx(1)
    assert ev.overlap(LEFT, RIGHT) == 0
    assert ev.overlap((0, 0, 1, 1), (0, 0, 1, 0.5)) == pytest.approx(0.5)


def test_every_kind_of_mistake_is_counted() -> None:
    truth = [ev.Item("pet_bottle", LEFT), ev.Item("sachet_packet", RIGHT)]
    found = [
        ev.Item("pet_bottle", LEFT, 0.9),
        ev.Item("pet_bottle", LEFT, 0.8),  # the same bottle again
        ev.Item("sachet_packet", RIGHT, 0.2),  # below the limit
    ]
    result = ev.score([photo(truth, found)], 0.25)
    assert result["found_and_right"] == 0.5
    assert result["missed"] == 0.5
    assert result["of_its_boxes_right"] == 0.5
    assert ev.score([photo(truth, found)], 0.1)["found_and_right"] == 1


def test_a_wrong_class_is_not_right_and_not_missed() -> None:
    pair = photo([ev.Item("other_hard", LEFT)], [ev.Item("cup_container", LEFT, 0.9)])
    result = ev.score([pair], 0.25)
    assert (result["found_and_right"], result["wrong_class"], result["missed"]) == (0, 1, 0)
    assert ev.per_class([pair], 0.25) == {"other_hard": {"cup_container": 1}}


def test_the_right_class_wins_when_two_items_overlap() -> None:
    truth = [ev.Item("other_hard", LEFT), ev.Item("pet_bottle", LEFT)]
    result = ev.score([photo(truth, [ev.Item("pet_bottle", LEFT, 0.9)])], 0.25)
    assert result["found_and_right"] == 0.5 and result["wrong_class"] == 0


def test_a_photo_without_plastic() -> None:
    result = ev.score([photo([], [])], 0.25)
    assert result["items"] == 0 and result["found_and_right"] is None
    assert ev.score([photo([], [ev.Item("pet_bottle", LEFT, 0.9)])], 0.25)["f1"] == 0


def test_mats_are_never_mixed_with_real_photos() -> None:
    item = ev.Item("pet_bottle", LEFT)
    real = ev.Photo("coxpwd", (item,) * 4, ())
    mat = ev.Photo("mats", (item,), (item,))
    result = ev.report([real, mat], 0.25)
    assert result["all"]["photos"] == result["4 or more items"]["photos"] == 1
    assert result["all"]["found_and_right"] == 0
    assert (
        result["mats"]["found_and_right"]
        == result["mats with 1 to 3 items"]["found_and_right"]
        == 1
    )
    assert "mats" not in ev.report([real], 0.25)
