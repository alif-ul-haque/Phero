import pytest

from phero_ml.boxes import Box, from_coco, from_yolo


def test_coco_pixels_become_shares_of_the_photo() -> None:
    box = from_coco([160, 120, 320, 240], width=640, height=480)
    assert box == Box(0.25, 0.25, 0.75, 0.75)
    assert box.to_yolo() == (0.5, 0.5, 0.5, 0.5)


def test_width_and_height_are_not_mixed_up_on_a_tall_photo() -> None:
    assert from_coco([0, 0, 180, 64], width=360, height=640) == Box(0, 0, 0.5, 0.1)


def test_yolo_box_keeps_its_place() -> None:
    assert from_yolo([0.5, 0.4, 0.2, 0.1]).to_yolo() == pytest.approx((0.5, 0.4, 0.2, 0.1))


def test_turned_box_becomes_the_upright_box_around_it() -> None:
    diamond = [0.5, 0.2, 0.8, 0.5, 0.5, 0.8, 0.2, 0.5]
    assert from_yolo(diamond) == Box(0.2, 0.2, 0.8, 0.8)


def test_polygon_with_any_number_of_corners() -> None:
    assert from_yolo([0.1, 0.1, 0.4, 0.2, 0.3, 0.6]) == Box(0.1, 0.1, 0.4, 0.6)


def test_box_is_cut_off_at_the_edge_of_the_photo() -> None:
    assert from_yolo([-0.1, 0.5, 0.5, -0.2, 1.1, 0.5, 0.5, 1.2]) == Box(0, 0, 1, 1)


@pytest.mark.parametrize("numbers", [[0.1], [0.1, 0.2, 0.3], [0.1, 0.2, 0.3, 0.4, 0.5]])
def test_broken_label_line_is_an_error(numbers: list[float]) -> None:
    with pytest.raises(ValueError):
        from_yolo(numbers)


def test_box_without_a_size_is_not_usable() -> None:
    assert not Box(0.5, 0.5, 0.5, 0.9).usable
    assert Box(0.5, 0.5, 0.51, 0.51).usable
