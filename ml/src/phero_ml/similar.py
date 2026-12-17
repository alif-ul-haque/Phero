"""Find photos that show the same thing: copies, crops of a series, the same item shot twice."""

from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

BITS = 256
Hashes = NDArray[np.uint64]


def read_photo(path: Path) -> NDArray[np.uint8]:
    """Like cv2.imread, which cannot open Windows paths with Bangla or curly quotes."""
    image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"cannot read {path}")
    return image.astype(np.uint8, copy=False)


def black_share(image: NDArray[np.uint8]) -> float:
    """How much of the photo is pure black, as in the corners of a turned copy."""
    return float((image.max(axis=2) <= 3).mean())


def fingerprint(image: NDArray[np.uint8]) -> Hashes:
    """256 bits: is each of 16 x 16 spots brighter than the spot to its left?"""
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(grey, (17, 16), interpolation=cv2.INTER_AREA).astype(np.int16)
    bits = small[:, 1:] > small[:, :-1]
    return np.packbits(bits).view(np.uint64)


def close_pairs(
    hashes: Hashes, max_distance: int, block: int = 512
) -> Iterator[tuple[int, int, int]]:
    """Every pair (i, j, distance) with i < j that differs in at most `max_distance` bits."""
    for start in range(0, len(hashes), block):
        rows = hashes[start : start + block]
        distance = np.zeros((len(rows), len(hashes) - start), dtype=np.uint16)
        for word in range(hashes.shape[1]):
            distance += np.bitwise_count(rows[:, word, None] ^ hashes[None, start:, word])
        for i, j in np.argwhere(distance <= max_distance):
            if i < j:
                yield start + int(i), start + int(j), int(distance[i, j])
