"""Block digits of a scale display, drawn bar by bar (ML-07)."""

from typing import Any

import cv2
import numpy as np

type Photo = np.ndarray[Any, Any]

# Bars of a block digit: a top, b and c right, d bottom, e and f left, g middle.
BARS = {
    "0": "abcdef",
    "1": "bc",
    "2": "abdeg",
    "3": "abcdg",
    "4": "bcfg",
    "5": "acdfg",
    "6": "acdefg",
    "7": "abc",
    "8": "abcdefg",
    "9": "abcdfg",
}


def draw_digit(
    photo: Photo, digit: str, x: int, y: int, height: int, thick: int, gap: float, ink: Any
) -> None:
    width, half = height // 2, height // 2
    ends = {
        "a": ((x, y), (x + width, y)),
        "g": ((x, y + half), (x + width, y + half)),
        "d": ((x, y + height), (x + width, y + height)),
        "f": ((x, y), (x, y + half)),
        "e": ((x, y + half), (x, y + height)),
        "b": ((x + width, y), (x + width, y + half)),
        "c": ((x + width, y + half), (x + width, y + height)),
    }
    for bar in BARS[digit]:
        start, end = (np.array(point, float) for point in ends[bar])
        along = (end - start) / np.linalg.norm(end - start)
        side = np.array([-along[1], along[0]]) * thick / 2
        start, end = start + along * thick * gap, end - along * thick * gap
        tip = along * thick / 2
        shape = [start, start + tip + side, end - tip + side, end, end - tip - side]
        shape.append(start + tip - side)
        cv2.fillPoly(photo, [np.array(shape).round().astype(np.int32)], ink)


def draw_number(
    photo: Photo, text: str, x: int, y: int, height: int, thick: int, gap: float, ink: Any
) -> None:
    """A number such as 2.80. `x` and `y` are the top left corner of the first digit."""
    for sign in text:
        if sign == ".":
            centre = (x - int(thick * 1.2), y + height)
            cv2.circle(photo, centre, int(thick * 0.6), ink, -1)
        else:
            draw_digit(photo, sign, x, y, height, thick, gap, ink)
            x += int(height * 0.5 + thick * 2.4)
