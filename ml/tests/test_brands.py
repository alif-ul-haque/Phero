from collections import Counter

import numpy as np
import pytest

from phero_ml.brands import (
    BRANDS,
    CLASSES,
    OTHER,
    Pack,
    address,
    cut_out,
    folds,
    mask_of,
    read_clean,
    read_street,
)
from phero_ml.cutouts import Cutout
from phero_ml.train_brand import (
    batch_of,
    best_temperature,
    calibration_error,
    chances,
    confusion,
    coverage_at,
    draw,
    reliability,
    report_on,
    square,
    varied,
)


def pack(brand: str, number: str, source: str = "street") -> Pack:
    return Pack(source, f"photo-{number}", 0, brand, number)


def test_the_sorted_list_can_be_used() -> None:
    street, clean = read_street(), read_clean()
    assert {p.brand for p in street} > {OTHER, *BRANDS}
    assert "unsure" not in {p.brand for p in street}
    assert {p.brand for p in clean} <= set(BRANDS)
    assert len({(p.photo, p.box) for p in street}) == len(street)
    assert all(p.number != "s" for p in street)
    assert Pack("street", "a", 0, "rin", "1").cls == 0  # Too few packs: still "other".


def test_no_pack_is_in_two_parts_and_every_part_has_every_brand() -> None:
    packs = read_street() + read_clean()
    part = folds(packs)
    parts: dict[str, set[int]] = {}
    for p, number in zip(packs, part, strict=True):
        parts.setdefault(p.number, set()).add(number)
    assert all(len(numbers) == 1 for numbers in parts.values())
    for number in range(5):
        assert {p.cls for p, n in zip(packs, part, strict=True) if n == number} == set(
            range(len(CLASSES))
        )


def test_parts_do_not_change() -> None:
    packs = [pack("lays", f"{n}") for n in range(20)]
    assert folds(packs) == folds(packs)
    assert Counter(folds(packs)) == {n: 4 for n in range(5)}


def test_the_address_of_a_clean_photo() -> None:
    assert address("8941154030418_1").endswith("/data/894/115/403/0418/1.400.jpg")


def test_a_pack_is_cut_out_with_a_border() -> None:
    crop, corner = cut_out(np.zeros((100, 200, 3), np.uint8), "0 0.5 0.5 0.5 0.5")
    assert crop.shape == (54, 108, 3)
    assert corner == (46, 23)
    assert cut_out(np.zeros((100, 200, 3), np.uint8), "0 0.5 0.5 1 1")[0].shape == (100, 200, 3)


def test_only_an_outline_that_fits_is_used() -> None:
    fits = Cutout("a", "train", 0, ((12, 12), (88, 12), (88, 88), (12, 88)))
    mask = mask_of((80, 80), (10, 10), [fits])
    assert mask[40, 40] == 255 and mask[0, 0] == 0
    other = Cutout("a", "train", 0, ((200, 200), (220, 200), (220, 220)))
    assert mask_of((80, 80), (10, 10), [other]).min() == 255
    assert mask_of((80, 80), (10, 10), []).min() == 255


def test_pictures_keep_the_shape_the_model_needs() -> None:
    crop = np.full((50, 100, 3), 200, np.uint8)
    flat = square(crop)
    assert flat.shape == (224, 224, 3)
    assert (flat[112] == 200).all() and (flat[0] == 114).all()
    rng = np.random.default_rng(0)
    new = varied(crop, np.full((50, 100), 255, np.uint8), rng)
    assert new.shape == (224, 224, 3) and new.dtype == np.uint8
    batch = batch_of([flat, new])
    assert batch.shape == (2, 3, 224, 224) and batch.dtype == np.float32


def test_the_app_prepares_packs_in_the_same_way() -> None:
    app = pytest.importorskip("phero.infrastructure.ai.models.brand")
    rng = np.random.default_rng(0)
    for shape in ((300, 170, 3), (60, 90, 3)):
        crop = rng.integers(0, 256, shape, dtype=np.uint8)
        np.testing.assert_allclose(batch_of([square(crop)])[0], app.prepare(crop, 224), atol=1e-6)
    from phero.application.ports.ml import Box

    photo = rng.integers(0, 256, (120, 200, 3), dtype=np.uint8)
    ours, _ = cut_out(photo, "0 0.5 0.5 0.5 0.4")
    np.testing.assert_array_equal(ours, app.cut_out(photo, Box(0.25, 0.3, 0.75, 0.7)))


def test_every_brand_is_shown_equally_often() -> None:
    packs = [pack("lays", "a")] * 50 + [pack("lays", "b")] + [pack("pran", "c")]
    packs += [pack(OTHER, f"o{n}") for n in range(100)]
    chosen = draw(packs, 4000, 0.4, np.random.default_rng(0))
    brands = Counter(packs[i].brand for i in chosen)
    assert brands["lays"] == pytest.approx(brands["pran"], rel=0.2)
    # Photos of the same pack do not push out another pack.
    numbers = Counter(packs[i].number for i in chosen)
    assert numbers["a"] == pytest.approx(numbers["b"], rel=0.2)


def test_the_temperature_makes_a_too_sure_model_honest() -> None:
    rng = np.random.default_rng(0)
    truth = rng.integers(0, 3, 2000)
    said = np.where(rng.random(2000) < 0.7, truth, (truth + 1) % 3)
    scores = np.eye(3)[said] * 6
    temperature = best_temperature(scores, truth)
    assert temperature > 1.5
    for t, wanted in ((1.0, 0.3), (temperature, 0.0)):
        sure = chances(scores, t).max(1)
        assert calibration_error(sure, said == truth) == pytest.approx(wanted, abs=0.05)


def test_the_report_counts_wrong_brands_and_unknown_packs() -> None:
    packs = [pack("lays", "1"), pack("lays", "2"), pack("pran", "3"), pack(OTHER, "4")]
    lays, pran = CLASSES.index("lays"), CLASSES.index("pran")
    chance = np.full((4, len(CLASSES)), 0.01)
    chance[0, lays] = chance[2, lays] = 0.9
    chance[1, lays] = 0.6  # Right, but not sure enough.
    chance[3, pran] = 0.8
    found = report_on(packs, chance, 0.7)
    assert found["at_conf_min"] == {
        "conf_min": 0.7,
        "branded_named_right": 1,
        "branded_named_wrong": 1,
        "branded_left_unknown": 1,
        "other_photos": 1,
        "other_given_a_brand": 1,
    }
    assert found["per_brand"]["lays"]["others_called_this"] == 1
    assert found["per_brand"]["lays"]["packs"] == 2


def test_coverage_stops_where_too_many_names_are_wrong() -> None:
    truth = np.array([1] * 20 + [2, 0, 0, 2])
    answer = np.array([1] * 20 + [1, 1, 0, 2])  # Two wrong names, the least sure ones.
    sure = np.array([0.99] * 19 + [0.9, 0.8, 0.7, 0.9, 0.2])
    found = coverage_at(0.95, truth, answer, sure)
    assert found == {"precision": 0.95, "coverage": round(20 / 22, 4), "conf": 0.8}
    assert coverage_at(0.95, truth, np.zeros(24, int), sure)["coverage"] == 0.0


def test_the_reliability_points_add_up_to_the_calibration_error() -> None:
    sure = np.array([0.95, 0.9, 0.55, 0.5, 0.3])
    right = np.array([True, False, True, True, False])
    points = reliability(sure, right, bins=10)
    assert [p["photos"] for p in points] == [1, 2, 2]
    assert points[-1] == {"from": 0.9, "to": 1.0, "photos": 2, "conf": 0.925, "right": 0.5}
    gap = sum(p["photos"] * abs(p["conf"] - p["right"]) for p in points) / len(sure)
    assert calibration_error(sure, right, bins=10) == pytest.approx(gap)


def test_the_confusion_table_counts_every_answer() -> None:
    truth = np.array([0, 1, 1, 2])
    answer = np.array([0, 1, 2, 2])
    table = confusion(truth, answer)
    assert table == {
        OTHER: {OTHER: 1},
        CLASSES[1]: {CLASSES[1]: 1, CLASSES[2]: 1},
        CLASSES[2]: {CLASSES[2]: 1},
    }
