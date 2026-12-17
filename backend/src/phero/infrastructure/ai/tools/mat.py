"""Find the Phero mat, straighten it and take a fingerprint of the pile on it (FR-INT-02).

Every photo shows the same mat, so comparing whole photos tells nothing. The fingerprint is taken
after the mat is straightened and its colour removed: only the items are compared.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np
from numpy.typing import NDArray

type Photo = NDArray[Any]

_LONG_SIDE_PX = 1600
_SIDE_PX = 512
_MARKERS = 4
# The border holds the printed corner markers and frame, which are the same in every photo.
_BORDER = 0.09
_MIN_MAT_SHARE = 0.25
_EDGE_MARGIN = 0.005
# Colour difference (Lab) from the mat that counts as an item. Shadows change only the lightness.
_ITEM_COLOUR_DIFF = 12
_SHADOW_LIGHTNESS = 25
_HASH_SIDE = 8


@dataclass(frozen=True, slots=True)
class Fingerprint:
    """64-bit perceptual hashes of one pile, seen from all four sides of the mat."""

    turns: tuple[int, int, int, int]
    covered: float

    @property
    def value(self) -> int:
        """The one that is stored. The other three are only used to search."""
        return self.turns[0]


def decode_photo(data: bytes) -> Photo:
    """Read a photo at one common size, so the same limits fit every phone camera."""
    photo = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if photo is None:
        raise ValueError("The photo could not be decoded")
    scale = _LONG_SIDE_PX / max(photo.shape)
    if scale < 1:
        photo = cv2.resize(photo, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return photo


def find_mat(photo: Photo) -> Photo | None:
    """The four corners of the mat: from its printed markers, else the largest bright sheet."""
    corners = _corners_from_markers(photo)
    return corners if corners is not None else _corners_from_outline(photo)


def fingerprint(photo: Photo, corners: Photo) -> Fingerprint:
    items, covered = _items_only(_straighten(photo, corners))
    return Fingerprint(
        turns=(
            _hash(items),
            _hash(np.rot90(items, 1)),
            _hash(np.rot90(items, 2)),
            _hash(np.rot90(items, 3)),
        ),
        covered=covered,
    )


def _corners_from_markers(photo: Photo) -> Photo | None:
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    found, ids, _ = cv2.aruco.ArucoDetector(dictionary).detectMarkers(photo)
    if ids is None or len(ids) != _MARKERS or len(set(ids.ravel().tolist())) != _MARKERS:
        return None
    markers = [m.reshape(4, 2) for m in found]
    middle = np.mean([m.mean(axis=0) for m in markers], axis=0)
    # The outer corner of each marker is the one farthest from the middle of the mat.
    outer = [m[np.argmax(np.linalg.norm(m - middle, axis=1))] for m in markers]
    return np.array(outer, np.float32)


def _corners_from_outline(photo: Photo) -> Photo | None:
    grey = cv2.GaussianBlur(cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY), (7, 7), 0)
    _, bright = cv2.threshold(grey, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    edges = cv2.dilate(cv2.Canny(grey, 40, 120), np.ones((5, 5), np.uint8))
    smallest = _MIN_MAT_SHARE * grey.size
    for shapes in (bright, edges):
        outlines, _ = cv2.findContours(shapes, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for outline in sorted(outlines, key=cv2.contourArea, reverse=True)[:2]:
            hull = cv2.convexHull(outline)
            corners = cv2.approxPolyDP(hull, 0.03 * cv2.arcLength(hull, True), True).reshape(-1, 2)
            if len(corners) == 4 and cv2.contourArea(corners) > smallest and _inside(corners, grey):
                return corners.astype(np.float32)
    return None


def _inside(corners: Photo, grey: Photo) -> bool:
    """A corner on the edge of the photo is where the photo ends, not where the mat ends."""
    height, width = grey.shape
    margin = _EDGE_MARGIN * max(grey.shape)
    return bool((corners > margin).all() and (corners < [width - margin, height - margin]).all())


def _straighten(photo: Photo, corners: Photo) -> Photo:
    """Top-down view of the mat as a square."""
    middle = corners.mean(axis=0)
    angle = np.arctan2(corners[:, 1] - middle[1], corners[:, 0] - middle[0])
    clockwise = corners[np.argsort(angle)]
    from_top_left = np.roll(clockwise, -int(np.argmin(clockwise.sum(axis=1))), axis=0)
    side = _SIDE_PX
    square = np.array([[0, 0], [side, 0], [side, side], [0, side]], np.float32)
    transform = cv2.getPerspectiveTransform(from_top_left.astype(np.float32), square)
    return cv2.warpPerspective(photo, transform, (side, side), flags=cv2.INTER_AREA)


def _items_only(mat: Photo) -> tuple[Photo, float]:
    """Grey picture where the mat is one flat colour, and the share of the mat under items."""
    border = int(_SIDE_PX * _BORDER)
    mat = mat[border:-border, border:-border]
    lab = cv2.cvtColor(mat, cv2.COLOR_BGR2LAB).astype(np.float32)
    lightness, colour = lab[..., 0], lab[..., 1:]

    # The mat is the most common colour.
    bins = (colour // 8).astype(np.int64)
    keys = bins[..., 0] * 32 + bins[..., 1]
    is_common = keys == np.bincount(keys.ravel()).argmax()
    mat_lightness = np.median(lightness[is_common])
    mat_colour = np.median(colour[is_common], axis=0)

    lightness_diff = np.maximum(np.abs(lightness - mat_lightness) - _SHADOW_LIGHTNESS, 0)
    diff = np.sqrt(((colour - mat_colour) ** 2).sum(axis=-1) + lightness_diff**2)
    is_item = diff > _ITEM_COLOUR_DIFF

    grey = cv2.cvtColor(mat, cv2.COLOR_BGR2GRAY).astype(np.float32)
    if not is_item.all():
        grey[~is_item] = np.median(grey[~is_item])
    return grey, float(is_item.mean())


def _hash(grey: Photo) -> int:
    """DCT perceptual hash (Zauner 2010) as a signed 64-bit number, which fits a BIGINT."""
    small = cv2.resize(np.ascontiguousarray(grey), (32, 32), interpolation=cv2.INTER_AREA)
    low = cv2.dct(small)[:_HASH_SIDE, :_HASH_SIDE].ravel()
    bits = np.packbits(low > np.median(low)).tobytes()
    return int.from_bytes(bits, "big", signed=True)


def hash_distance(a: int, b: int) -> int:
    """How many of the 64 bits differ."""
    return ((a ^ b) & 0xFFFF_FFFF_FFFF_FFFF).bit_count()
