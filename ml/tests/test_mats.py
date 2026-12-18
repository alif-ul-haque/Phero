"""Cutting items out of photos and laying them on an artificial mat (ML-03)."""

from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml

from phero_ml import cutouts as co
from phero_ml import mats
from phero_ml.boxes import Box

RED = (20, 20, 230)


def square_item(split: str = "train", cls: int = 0, photo: str = "set/red") -> co.Cutout:
    return co.Cutout(photo, split, cls, ((100, 100), (300, 100), (300, 220), (100, 220)))


@pytest.fixture
def data(tmp_path: Path) -> Path:
    """A tiny training set: one photo with a red pack and one empty floor."""
    for kind in ("images", "labels"):
        (tmp_path / kind / "set").mkdir(parents=True)
    photo = np.full((400, 400, 3), 90, np.uint8)
    photo[100:221, 100:301] = RED
    cv2.imwrite(str(tmp_path / "images/set/red.jpg"), photo)
    cv2.imwrite(str(tmp_path / "images/set/floor.jpg"), np.full((300, 400, 3), 150, np.uint8))
    (tmp_path / "labels/set/red.txt").write_text("0 0.5 0.4 0.5 0.3\n")
    (tmp_path / "labels/set/floor.txt").write_text("")
    for split in ("train", "val", "test"):
        (tmp_path / f"{split}.txt").write_text("./images/set/red.jpg\n./images/set/floor.jpg\n")
    names = dict(enumerate("abcdef"))
    (tmp_path / "merged.yaml").write_text(yaml.safe_dump({"test": "test.txt", "names": names}))
    return tmp_path


def test_only_whole_items_without_neighbours_are_cut_out() -> None:
    item = Box(0.2, 0.2, 0.6, 0.6)
    assert co.stands_alone(item, [Box(0.7, 0.7, 0.9, 0.9)])
    assert not co.stands_alone(item, [Box(0.5, 0.5, 0.9, 0.9)])
    assert not co.stands_alone(Box(0.0, 0.2, 0.6, 0.6), [])


def test_outline_must_fill_the_box_and_be_one_piece() -> None:
    box = Box(0.2, 0.2, 0.8, 0.8)
    mask = np.zeros((200, 200), np.uint8)
    mask[40:160, 40:160] = 1
    outline = co.outline_of(mask, box)
    assert outline is not None and {(40, 40), (159, 159)} <= set(outline)
    mask[40:160, 90:110] = 0
    assert co.outline_of(mask, box) is None  # Two halves.
    small = np.zeros((200, 200), np.uint8)
    small[40:80, 40:80] = 1
    assert co.outline_of(small, box) is None  # Only a part of the item.
    assert co.outline_of(np.zeros((200, 200), np.uint8), box) is None


def test_outlines_survive_saving_and_give_the_same_file(tmp_path: Path) -> None:
    items = [square_item(), square_item("test", co.NOT_PLASTIC)]
    co.save(items, tmp_path / "a.gz")
    co.save(items, tmp_path / "b.gz")
    assert co.load(tmp_path / "a.gz") == items
    assert (tmp_path / "a.gz").read_bytes() == (tmp_path / "b.gz").read_bytes()


def test_our_outlines_keep_every_photo_in_one_split() -> None:
    split_of: dict[str, str] = {}
    for item in co.load():
        assert split_of.setdefault(item.photo, item.split) == item.split
    assert set(split_of.values()) == {"train", "val", "test"}


def empty_mat() -> mats.Scene:
    """A green mat seen exactly from above, 2 pixels per millimetre."""
    photo = np.full((840, 1188, 3), (70, 140, 60), np.uint8)
    return mats.Scene(photo, np.zeros((840, 1188), np.int16), np.diag([2.0, 2.0, 1.0]))


def test_the_box_fits_the_item_exactly(data: Path) -> None:
    for seed in range(5):
        scene = empty_mat()
        rng = np.random.default_rng(seed)
        assert mats.lay(scene, mats.cut(square_item(), data), rng)
        ((cls, x, y, w, h),) = mats.boxes_of(scene)
        blue, _, red = (scene.photo[..., i].astype(int) for i in range(3))
        ys, xs = np.nonzero(red - blue > 90)
        found = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
        box = ((x - w / 2) * 1188, (y - h / 2) * 840, (x + w / 2) * 1188, (y + h / 2) * 840)
        assert cls == 0
        assert np.abs(np.subtract(found, box)).max() < 3  # The edge is soft.


def test_no_item_disappears_under_others(data: Path) -> None:
    scene, rng = empty_mat(), np.random.default_rng(1)
    piece = mats.cut(square_item(), data)
    laid = sum(mats.lay(scene, piece, rng) for _ in range(120))
    assert 10 < laid < 120  # The mat is full at some point.
    for number, size in enumerate(scene.sizes, start=1):
        seen = int((scene.top == number).sum())
        assert seen == scene.visible[number - 1]
        assert seen >= (1 - mats.MAX_COVERED) * size


def test_things_that_are_not_plastic_get_no_box(data: Path) -> None:
    scene, rng = empty_mat(), np.random.default_rng(0)
    assert mats.lay(scene, mats.cut(square_item(cls=co.NOT_PLASTIC), data), rng)
    assert (scene.top > 0).any()
    assert mats.boxes_of(scene) == []


def test_mats_are_the_same_every_time_and_keep_the_splits(data: Path) -> None:
    items = [square_item(split) for split in ("train", "val", "test")]
    count = {"train": 3, "val": 1, "test": 2}
    first = mats.write(data, items, count)
    labels = {f.name: f.read_text() for f in (data / "labels/mats").iterdir()}
    photo = (data / "images/mats/train-00002.jpg").read_bytes()
    second = mats.write(data, items, count)
    assert first == second
    assert labels == {f.name: f.read_text() for f in (data / "labels/mats").iterdir()}
    assert photo == (data / "images/mats/train-00002.jpg").read_bytes()
    assert first["test"]["mats"] == 2 and first["train"]["items"] >= 3

    config = yaml.safe_load((data / "mats.yaml").read_text())
    assert config["train"] == ["train.txt", "mats_train.txt"]
    assert config["test"] == "test.txt"  # Stage 1 and 2 get the same exam.
    for split, number in count.items():
        lines = (data / f"mats_{split}.txt").read_text().split()
        assert len(lines) == number and all((data / line).exists() for line in lines)


def test_the_floor_comes_from_photos_without_plastic(data: Path) -> None:
    mats.write(data, [square_item(s) for s in ("train", "val", "test")], {"train": 1})
    assert [path.name for path in mats.empty_photos(data, "train")] == ["floor.jpg"]


def test_a_second_photo_can_show_the_same_mat() -> None:
    mat = np.zeros((840, 1188, 3), np.uint8)
    mat[:, :, 2] = 200  # A red mat that `draw_mat` would never draw.
    scene = mats.empty_scene([], np.random.default_rng(3), mat=mat)
    middle = scene.photo[scene.photo.shape[0] // 2, scene.photo.shape[1] // 2]
    assert middle.tolist() == [0, 0, 200]
    drawn = mats.empty_scene([], np.random.default_rng(3))
    assert drawn.photo[drawn.photo.shape[0] // 2, drawn.photo.shape[1] // 2].tolist() != [0, 0, 200]
