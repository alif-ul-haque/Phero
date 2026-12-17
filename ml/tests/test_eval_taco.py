"""The TACO test picks the right photos and does not judge items with an unclear label."""

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from phero_ml.paths import CONFIGS

pytest.importorskip("phero", reason="needs the backend environment")
pytest.importorskip("onnxruntime")

from phero.domain.model.verification import DetectorClass  # noqa: E402


def load() -> Any:
    file = Path(__file__).resolve().parents[1] / "eval" / "eval_taco.py"
    spec = importlib.util.spec_from_file_location("eval_taco", file)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["eval_taco"] = module  # dataclasses look their module up
    spec.loader.exec_module(module)
    return module


ev = load()
RULES = {
    "min_items": 2,
    "min_side": 0.03,
    "classes": {"pet_bottle": ["Bottle"], "straw_cutlery": ["Straw"]},
    "unclear": ["Litter"],
}
NAMES = ["Bottle", "Straw", "Litter", "Cigarette"]


def labels(*items: tuple[str, list[float]]) -> dict[str, Any]:
    return {
        "categories": [{"id": number, "name": name} for number, name in enumerate(NAMES)],
        "images": [{"id": 7, "width": 1000, "height": 500, "flickr_url": "https://x.test/7.jpg"}],
        "annotations": [
            {"image_id": 7, "category_id": NAMES.index(name), "bbox": box} for name, box in items
        ],
    }


def test_boxes_become_parts_of_the_photo() -> None:
    found = ev.read_scenes(
        labels(
            ("Bottle", [100, 50, 200, 100]),
            ("Straw", [500, 100, 100, 10]),
            ("Straw", [0, 0, 20, 5]),  # too small to judge
            ("Litter", [900, 400, 100, 100]),
            ("Cigarette", [700, 100, 50, 50]),
        ),
        RULES,
    )
    (scene,) = found
    assert [item.cls for item in scene.items] == ["pet_bottle", "straw_cutlery"]
    assert scene.items[0].box == pytest.approx((0.1, 0.1, 0.3, 0.3))
    assert len(scene.unclear) == 2


def test_a_photo_with_too_few_items_is_left_out() -> None:
    few = labels(("Bottle", [100, 50, 200, 100]), ("Litter", [900, 400, 100, 100]))
    assert ev.read_scenes(few, RULES) == []


def test_an_unknown_label_stops_the_test() -> None:
    rules = {**RULES, "unclear": ["Bag of chips"]}
    with pytest.raises(ValueError, match="Bag of chips"):
        ev.read_scenes(labels(), rules)


def test_a_box_on_an_unclear_item_is_not_judged() -> None:
    real, vague = (0.0, 0.0, 0.2, 0.2), (0.5, 0.5, 1.0, 1.0)
    photo = ev.Photo(
        "taco",
        (ev.Item("pet_bottle", real),),
        (
            ev.Item("pet_bottle", real, 0.9),
            ev.Item("sachet_packet", (0.6, 0.6, 0.8, 0.8), 0.9),  # on the unclear item
            ev.Item("sachet_packet", (0.3, 0.0, 0.4, 0.1), 0.9),  # on nothing: a mistake
        ),
    )
    result = ev.score([ev.without_unclear(photo, (vague,))], 0.25)
    assert result["found_and_right"] == 1 and result["of_its_boxes_right"] == 0.5


def test_a_real_item_inside_an_unclear_one_still_counts() -> None:
    real = (0.6, 0.6, 0.8, 0.8)
    photo = ev.Photo("taco", (ev.Item("cup_container", real),), (ev.Item("cup_container", real),))
    assert ev.without_unclear(photo, ((0.5, 0.5, 1.0, 1.0),)) == photo


def test_the_real_rules_name_every_class_once() -> None:
    rules = yaml.safe_load((CONFIGS / "taco.yaml").read_text(encoding="utf-8"))
    assert set(rules["classes"]) == {cls.value for cls in DetectorClass}
    names = [name for group in rules["classes"].values() for name in group] + rules["unclear"]
    assert len(names) == len(set(names))


def test_items_are_counted_by_their_size() -> None:
    small, big = (0.0, 0.0, 0.05, 0.05), (0.5, 0.0, 0.8, 0.3)
    truth = (ev.Item("pet_bottle", small), ev.Item("pet_bottle", big))
    scene = ev.Scene("7.jpg", "", (1000, 1000), truth, ())
    photo = ev.Photo("taco", truth, (ev.Item("pet_bottle", big, 0.9),))
    assert ev.by_size([scene], [photo], 0.25) == {
        "from 0.03": {"items": 1, "found_and_right": 0.0},
        "from 0.20": {"items": 1, "found_and_right": 1.0},
    }
