import json
from pathlib import Path

import pytest

from phero_ml.boxes import Box
from phero_ml.labels import UnknownLabelError, load_label_map
from phero_ml.readers import Item, RawPhoto, read_dataset


def test_label_map_covers_the_four_datasets() -> None:
    labels = load_label_map()
    assert labels.classes[0] == "sachet_packet" and len(labels.classes) == 6
    assert set(labels.sources) == {"plasticvision_bd", "coxpwd", "ugv_nbwaste", "bwisd"}
    assert labels.target("coxpwd", "spoon") == "straw_cutlery"


def test_rules_of_srs_appendix_b() -> None:
    labels = load_label_map()
    assert labels.target("ugv_nbwaste", "medicine") == "reject"
    assert labels.target("ugv_nbwaste", "cocksheet") == "reject"
    assert labels.target("bwisd", "Non-Woven-Shopping-Bag") == "polythene_film"


def test_new_label_stops_the_build() -> None:
    with pytest.raises(UnknownLabelError, match="jerrycan"):
        load_label_map().target("coxpwd", "jerrycan")


def test_typo_in_the_label_map_is_found(tmp_path: Path) -> None:
    file = tmp_path / "labelmap.yaml"
    file.write_text("classes: [{id: 0, name: a}]\nsources: {x: {cup: b}}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown class"):
        load_label_map(file)


def test_read_coco(tmp_path: Path) -> None:
    (tmp_path / "train").mkdir()
    data = {
        "categories": [{"id": 1, "name": "packet"}],
        "images": [
            {"id": 7, "file_name": "a.jpg", "width": 100, "height": 200},
            {"id": 8, "file_name": "b.jpg", "width": 100, "height": 200},
        ],
        "annotations": [{"image_id": 7, "category_id": 1, "bbox": [10, 20, 30, 40]}],
    }
    (tmp_path / "train" / "_annotations.coco.json").write_text(json.dumps(data), encoding="utf-8")
    first, second = read_dataset("coxpwd", tmp_path)
    assert first.items == (Item("packet", Box(0.1, 0.1, 0.4, 0.3)),)
    assert first.path == tmp_path / "train" / "a.jpg"
    assert second.items == ()


@pytest.mark.parametrize("names", ["[cup, straw]", "{0: cup, 1: straw}"])
def test_read_yolo_with_boxes_and_turned_boxes(tmp_path: Path, names: str) -> None:
    folder = tmp_path / "images" / "set" / "train"  # "images" higher up must not matter.
    for kind in ("images", "labels"):
        (folder / kind).mkdir(parents=True)
    (tmp_path / "images" / "set" / "data.yaml").write_text(f"names: {names}\n", encoding="utf-8")
    (folder / "images" / "a.JPG").touch()
    lines = "1 0.5 0.5 0.2 0.2\n\n0 0.1 0.1 0.3 0.1 0.3 0.2 0.1 0.2\n"
    (folder / "labels" / "a.txt").write_text(lines, encoding="utf-8")
    (photo,) = read_dataset("x", tmp_path)
    assert [item.label for item in photo.items] == ["straw", "cup"]
    assert photo.items[1].box == Box(0.1, 0.1, 0.3, 0.2)


def test_photo_without_a_label_file_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "a.jpg").touch()
    (tmp_path / "data.yaml").write_text("names: [cup]\n", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="no labels"):
        read_dataset("x", tmp_path)


def test_original_name_is_the_same_for_every_copy() -> None:
    names = ["IMG_1_jpg.rf.aaa.jpg", "IMG_1_jpg.rf.bbb.jpg"]
    assert {RawPhoto("x", Path(name), ()).original for name in names} == {"IMG_1_jpg"}
