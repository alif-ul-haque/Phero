"""Generated mat photos for tests; no real shop photo is stored in git."""

from __future__ import annotations

import cv2
import numpy as np

Photo = np.ndarray


def mat_photo(width: int = 1600) -> Photo:
    """A light mat with 40 coloured packs that carry text, like a real drop-off."""
    rng = np.random.default_rng(7)
    photo = np.full((1200, 1600, 3), 215, np.uint8)
    for _ in range(40):
        x, y = int(rng.integers(0, 1450)), int(rng.integers(0, 1080))
        colour = [int(c) for c in rng.integers(40, 230, 3)]
        cv2.rectangle(photo, (x, y), (x + 140, y + 100), colour, -1)
        cv2.putText(photo, "PACK", (x + 8, y + 60), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (20, 20, 20), 3)
    return cv2.resize(photo, (width, width * 3 // 4), interpolation=cv2.INTER_AREA)


def jpeg(photo: Photo) -> bytes:
    return cv2.imencode(".jpg", photo, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()
