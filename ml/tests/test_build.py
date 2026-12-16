import json
from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml

from phero_ml.boxes import Box
from phero_ml.build import (
    Photo,
    convert,
    limit_empty,
    one_per_original,
    prepare,
    repeats,
    statistics,
    write,
)
from phero_ml.labels import UnknownLabelError, load_label_map
from phero_ml.readers import Item, RawPhoto

LABELS = load_label_map()
BOX = Box(0.2, 0.2, 0.6, 0.6)


def raw(name: str, *labels: str, dataset: str = "coxpwd") -> RawPhoto:
    return RawPhoto(dataset, Path(name), tuple(Item(label, BOX) for label in labels))


def photo(name: str, *classes: int, split: str = "train") -> Photo:
    return Photo(raw(name), tuple((c, BOX) for c in classes), session=name, split=split)


def test_rejected_item_gets_no_box_but_the_photo_stays() -> None:
    converted = convert(raw("a.jpg", "rope", "packet"), LABELS)
    assert converted is not None
    assert converted.boxes == ((0, BOX),)


def test_photo_with_an_unclear_item_is_left_out() -> None:
    assert convert(raw("a.jpg", "packet", "others"), LABELS) is None


def test_same_box_twice_counts_once() -> None:
    converted = convert(raw("a.jpg", "spoon", "straw"), LABELS)
    assert converted is not None
    assert converted.boxes == ((4, BOX),)


def test_number_of_photos_without_plastic_is_limited() -> None:
    photos = [photo(f"p{n}", 0) for n in range(50)] + [photo(f"e{n}") for n in range(50)]
    kept = limit_empty(photos, share=0.1)
    assert sum(not p.boxes for p in kept) == 5
    assert sum(bool(p.boxes) for p in kept) == 50


def test_rare_class_is_shown_more_often() -> None:
    photos = [photo(f"a{n}", 0) for n in range(95)] + [photo(f"b{n}", 0, 5) for n in range(5)]
    times = repeats(photos)
    assert times[0] == 1
    assert times[-1] == 2  # sqrt(0.20 / 0.05)


def make_photo(path: Path, seed: int, size: tuple[int, int] = (640, 480)) -> None:
    noise = np.random.default_rng(seed).integers(0, 255, (12, 12, 3), dtype=np.uint8)
    pixels = cv2.resize(noise, size, interpolation=cv2.INTER_CUBIC)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(cv2.imencode(path.suffix, pixels)[1].tobytes())


def test_copy_with_the_least_black_is_kept(tmp_path: Path) -> None:
    photos = []
    for number, corner in ((1, 90), (2, 20), (3, 60)):
        path = tmp_path / f"a.rf.{number}.png"
        pixels = np.full((100, 100, 3), 120, dtype=np.uint8)
        pixels[:corner, :corner] = 0
        path.write_bytes(cv2.imencode(".png", pixels)[1].tobytes())
        photos.append(raw(str(path)))
    other = raw(str(tmp_path / "b.rf.1.jpg"))
    assert one_per_original([*photos, other]) == [photos[1], other]


def make_dataset(folder: Path) -> list[RawPhoto]:
    photos = []
    for n in range(60):  # 20 days, 3 photos in a row on each.
        name = f"PXL_202509{1 + n // 3:02d}_1000{n % 3:02d}000_jpg.rf.x.jpg"
        path = folder / "train" / name
        make_photo(path, seed=n)
        dataset = "coxpwd" if n % 2 else "plasticvision_bd"
        label = "cup" if n % 2 else "Plastic-Straw"
        photos.append(RawPhoto(dataset, path, (Item(label, BOX),)))
    return photos


def lines_of(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def test_whole_build(tmp_path: Path) -> None:
    source = make_dataset(tmp_path / "raw")
    again = tmp_path / "raw" / "test" / "IMG_1_jpg.rf.y.jpg"  # The second photo, smaller.
    make_photo(again, seed=1, size=(320, 240))
    big = tmp_path / "raw" / "test" / "বড় ছবি.png"
    make_photo(big, seed=99, size=(3000, 2000))
    unlabelled = tmp_path / "raw" / "test" / "unlabelled.jpg"
    make_photo(unlabelled, seed=100)
    source += [
        RawPhoto("coxpwd", again, (Item("cup", BOX),)),
        RawPhoto("coxpwd", big, (Item("bottle", BOX),)),
        RawPhoto("coxpwd", unlabelled, ()),
    ]

    photos, log = prepare(source, LABELS)
    assert len(photos) == 61
    assert log["coxpwd"]["left out: same photo again"] == 1
    assert log["coxpwd"]["left out: no labels"] == 1
    splits: dict[str, set[str]] = {}
    for p in photos:
        splits.setdefault(p.session, set()).add(p.split)
    assert all(len(found) == 1 for found in splits.values())

    out = tmp_path / "out"
    checksum = write(photos, out, LABELS)
    listed = {line for split in ("train", "val", "test") for line in lines_of(out / f"{split}.txt")}
    assert len(listed) == 61
    for line in listed:
        assert (out / line).exists()
        assert (out / line.replace("/images/", "/labels/").replace(".jpg", ".txt")).exists()
    for split in ("val", "test"):
        lines = lines_of(out / f"{split}.txt")
        assert len(lines) == len(set(lines)) > 0  # Only training photos are repeated.
    baseline = "".join(lines_of(out / "baseline_train.txt"))
    assert "plasticvision_bd" in baseline and "coxpwd" not in baseline
    config = yaml.safe_load((out / "merged.yaml").read_text(encoding="utf-8"))
    assert config["names"] == dict(enumerate(LABELS.classes))

    bottle = next(p for p in photos if 2 in p.classes)
    saved = cv2.imdecode(np.fromfile(out / "images" / f"{bottle.name}.jpg", np.uint8), 1)
    assert saved is not None and saved.shape == (853, 1280, 3)
    assert lines_of(out / "labels" / f"{bottle.name}.txt") == [
        "2 0.400000 0.400000 0.400000 0.400000"
    ]

    stats = statistics(photos, log, LABELS)
    assert json.loads(json.dumps(stats))["photos"] == 61
    assert stats["boxes"] == {
        "sachet_packet": 0,
        "polythene_film": 0,
        "pet_bottle": 1,
        "cup_container": 30,
        "straw_cutlery": 30,
        "other_hard": 0,
    }

    photos_again, _ = prepare(source[::-1], LABELS)
    assert write(photos_again, tmp_path / "again", LABELS) == checksum


def test_unknown_label_stops_the_build(tmp_path: Path) -> None:
    path = tmp_path / "a.jpg"
    make_photo(path, seed=1)
    with pytest.raises(UnknownLabelError, match="jerrycan"):
        prepare([RawPhoto("coxpwd", path, (Item("jerrycan", BOX),))], LABELS)
