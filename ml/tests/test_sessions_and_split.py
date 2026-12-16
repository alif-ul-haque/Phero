from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pytest

from phero_ml.readers import RawPhoto
from phero_ml.sessions import join, name_sessions, taken_at
from phero_ml.similar import close_pairs, fingerprint
from phero_ml.split import LeakError, check_no_leak, split_sessions


def sessions_of(*names: str, dataset: str = "x") -> list[str]:
    return name_sessions([RawPhoto(dataset, Path(f"{name}.rf.1.jpg"), ()) for name in names])


@pytest.mark.parametrize(
    "name",
    [
        "PXL_20250922_054005695_jpg",
        "IMG_20250922_054005_jpg",
        "20250922_054005_jpg",
        "IMG20250922054005_jpg",
        "WhatsApp-Image-2025-09-22-at-05_40_05_ab12_jpg",
    ],
)
def test_time_is_read_from_the_name(name: str) -> None:
    assert taken_at(name) == datetime(2025, 9, 22, 5, 40, 5)


@pytest.mark.parametrize("name", ["IMG_8052_JPG", "waste-data-274-_jpg", "IMG_20251399_999999_jpg"])
def test_name_without_a_time(name: str) -> None:
    assert taken_at(name) is None


def test_photos_within_two_minutes_are_one_session() -> None:
    a, b, c, d = sessions_of(
        "PXL_20250922_100000000",
        "PXL_20250922_100150000",
        "PXL_20250922_100340000",  # 1:50 after the one before it.
        "PXL_20250922_100600000",  # 2:20 later.
    )
    assert a == b == c != d


def test_sessions_do_not_mix_datasets() -> None:
    name = "PXL_20250922_100000000"
    assert sessions_of(name, dataset="a") != sessions_of(name, dataset="b")


def test_whatsapp_photos_of_one_day_are_one_session() -> None:
    a, b, c = sessions_of("IMG-20250228-WA0306", "IMG-20250228-WA0001", "IMG-20250301-WA0001")
    assert a == b != c


def test_camera_numbers_in_a_row_are_one_session() -> None:
    a, b, c, d = sessions_of("IMG_8052_JPG", "IMG_8060_JPG", "IMG_8440_JPG", "IMG_8052_jpeg_jpg")
    assert a == b == d != c


def test_join_works_across_several_steps() -> None:
    joined = join(["a", "b", "c", "d"], [(2, 1), (1, 0)])
    assert joined == ["a", "a", "a", "d"]


def test_smaller_copy_looks_the_same_and_another_photo_does_not() -> None:
    rng = np.random.default_rng(1)
    first, other = (
        cv2.resize(rng.integers(0, 255, (20, 20, 3), dtype=np.uint8), (640, 480)) for _ in range(2)
    )
    copy = cv2.resize(first, (320, 240), interpolation=cv2.INTER_AREA)
    hashes = np.array([fingerprint(np.asarray(p, dtype=np.uint8)) for p in (first, other, copy)])
    pairs = {(i, j) for i, j, _ in close_pairs(hashes, 36, block=2)}
    assert pairs == {(0, 2)}


def test_close_pairs_finds_every_pair_in_any_block_size() -> None:
    hashes = np.random.default_rng(2).integers(0, 2**8, (40, 4), dtype=np.uint64)
    expected = {
        (i, j, int(np.bitwise_count(hashes[i] ^ hashes[j]).sum()))
        for i in range(40)
        for j in range(i + 1, 40)
    }
    for block in (1, 7, 100):
        assert set(close_pairs(hashes, 256, block)) == expected


def test_no_session_is_in_two_splits_and_every_class_is_everywhere() -> None:
    rng = np.random.default_rng(3)
    sessions = [f"s{n}" for n in rng.integers(0, 300, 5000)]
    contents = [["photo", "common"] if n else ["photo", "rare"] for n in rng.integers(0, 20, 5000)]
    where = split_sessions(sessions, contents)
    splits = [where[s] for s in sessions]
    check_no_leak(sessions, splits)
    for key in ("photo", "common", "rare"):
        rows = [split for split, content in zip(splits, contents, strict=True) if key in content]
        assert rows.count("train") / len(rows) == pytest.approx(0.8, abs=0.04)
        assert rows.count("test") / len(rows) == pytest.approx(0.1, abs=0.03)


def test_split_does_not_depend_on_the_order() -> None:
    sessions = [f"s{n % 40}" for n in range(400)]
    contents = [["photo"]] * 400
    assert split_sessions(sessions, contents) == split_sessions(sessions[::-1], contents)


def test_very_big_session_goes_to_training() -> None:
    sessions = ["big"] * 60 + [f"s{n}" for n in range(40)]
    assert split_sessions(sessions, [["photo"]] * 100)["big"] == "train"


def test_leak_is_found() -> None:
    with pytest.raises(LeakError, match="s1"):
        check_no_leak(["s1", "s2", "s1"], ["train", "val", "test"])
