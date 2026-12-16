"""Generated mat photos for tests; no real shop photo is stored in git."""

from __future__ import annotations

import cv2
import numpy as np

Photo = np.ndarray

_MAT_W, _MAT_H = 1414, 1000


def mat_photo(width: int = 1600) -> Photo:
    """A close-up of 40 coloured packs that carry text. The edges of the mat are not visible."""
    rng = np.random.default_rng(7)
    photo = np.full((1200, 1600, 3), 215, np.uint8)
    for _ in range(40):
        x, y = int(rng.integers(0, 1450)), int(rng.integers(0, 1080))
        colour = [int(c) for c in rng.integers(40, 230, 3)]
        cv2.rectangle(photo, (x, y), (x + 140, y + 100), colour, -1)
        cv2.putText(photo, "PACK", (x + 8, y + 60), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (20, 20, 20), 3)
    return cv2.resize(photo, (width, width * 3 // 4), interpolation=cv2.INTER_AREA)


def pile(seed: int, *, items: int = 40, markers: bool = True) -> Photo:
    """A printed mat with packs on it. The same seed gives the same pile."""
    rng = np.random.default_rng(seed)
    mat = np.full((_MAT_H, _MAT_W, 3), (205, 214, 200), np.uint8)
    cv2.rectangle(mat, (8, 8), (_MAT_W - 8, _MAT_H - 8), (120, 130, 110), 4)
    for _ in range(items):
        centre = (rng.uniform(170, _MAT_W - 170), rng.uniform(150, _MAT_H - 150))
        size = rng.uniform(40, 90)
        corners = cv2.boxPoints((centre, (size * 1.4, size), rng.uniform(0, 180))).astype(int)
        cv2.fillPoly(mat, [corners], [int(c) for c in rng.integers(20, 250, 3)])
        cv2.polylines(mat, [corners], True, (30, 30, 30), 2)
    if markers:
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        right, bottom = _MAT_W - 115, _MAT_H - 115
        for number, (x, y) in enumerate([(25, 25), (right, 25), (right, bottom), (25, bottom)]):
            mat[y - 8 : y + 98, x - 8 : x + 98] = 255
            marker = cv2.aruco.generateImageMarker(dictionary, number, 90)
            mat[y : y + 90, x : x + 90] = marker[..., None]
    return mat


def photograph(mat: Photo, *, shot: int) -> Photo:
    """One phone photo of the mat: each `shot` has its own angle, distance, light and noise."""
    rng = np.random.default_rng(1000 + shot)
    width, height = 1600, 1200
    scale = min(width / _MAT_W, height / _MAT_H) * rng.uniform(0.66, 0.82)
    size = np.array([_MAT_W, _MAT_H])
    corners = np.array([[0, 0], [_MAT_W, 0], [_MAT_W, _MAT_H], [0, _MAT_H]], np.float32)

    angle = np.deg2rad(rng.uniform(-8, 8))
    turn = np.array([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]])
    seen = (corners - size / 2) * scale @ turn + [width / 2, height / 2]
    seen += rng.uniform(-0.06, 0.06, (4, 2)) * size * scale
    view = cv2.getPerspectiveTransform(corners, seen.astype(np.float32))
    photo = cv2.warpPerspective(mat, view, (width, height), borderValue=(60, 80, 110))

    light = np.linspace(rng.uniform(0.75, 1.0), rng.uniform(1.0, 1.2), width, dtype=np.float32)
    lit = photo * light[None, :, None] + 4 * rng.standard_normal(photo.shape, np.float32)
    return cv2.GaussianBlur(np.clip(lit, 0, 255).astype(np.uint8), (0, 0), 0.8)


def jpeg(photo: Photo) -> bytes:
    return cv2.imencode(".jpg", photo, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()
