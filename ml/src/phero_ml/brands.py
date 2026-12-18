"""Packs with a known brand, to train and test the brand model (ML-04, FR-BRD-01).

Two kinds of photos:

- `street`: sachets from the public photos of the detector, dirty and crumpled. One reader
  (Claude) sorted them by eye. `configs/brand_packs.csv` has the list.
- `clean`: product photos from Open Food Facts. `configs/brand_photos.csv` has the list. The photos
  are downloaded on the first run.

Photos of one pack, or of one moment, share a pack number. They never sit in two parts.
"""

import csv
import random
import time
import urllib.request
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from phero_ml.cutouts import Cutout, load
from phero_ml.download import HEADERS
from phero_ml.paths import CONFIGS, PROCESSED, RAW
from phero_ml.similar import read_photo

Photo = NDArray[np.uint8]

OTHER = "other"  # The model may say: none of the brands I know.
UNSURE = "unsure"  # The reader could not tell. Neither right nor wrong, so never used.
# Brands with too few packs to learn (fresh, poppers, rin) count as "other" for now.
BRANDS = ("bombay_sweets", "detos", "kurkure", "kurmure", "lays", "olympic", "pran", "ruchi")
CLASSES = (OTHER, *BRANDS)

DATA = PROCESSED / "detector"
CLEAN = RAW / "brand_photos"
BUCKET = "https://openfoodfacts-images.s3.eu-west-3.amazonaws.com/data"

MARGIN = 0.04  # Part of the box that is added on every side, because boxes are not exact.


@dataclass(frozen=True)
class Pack:
    source: str  # street or clean
    photo: str
    box: int  # Line in the label file. 0 for clean photos: the whole photo is the pack.
    brand: str
    number: str  # Photos with the same number show the same pack.

    @property
    def cls(self) -> int:
        return CLASSES.index(self.brand) if self.brand in CLASSES else 0


def read_street(path: Path = CONFIGS / "brand_packs.csv") -> list[Pack]:
    with path.open(encoding="utf-8", newline="") as file:
        return [
            Pack("street", row["photo"], int(row["box"]), row["brand_key"], f"s{row['pack']}")
            for row in csv.DictReader(file)
            if row["brand_key"] != UNSURE
        ]


def read_clean(path: Path = CONFIGS / "brand_photos.csv") -> list[Pack]:
    with path.open(encoding="utf-8", newline="") as file:
        return [
            Pack("clean", f"{row['barcode']}_{row['photo']}", 0, row["brand_key"], row["barcode"])
            for row in csv.DictReader(file)
        ]


def address(photo: str) -> str:
    """Where Open Food Facts keeps a photo: the barcode is cut into folders."""
    code, number = photo.split("_")
    return f"{BUCKET}/{code[:3]}/{code[3:6]}/{code[6:9]}/{code[9:]}/{number}.400.jpg"


def download(packs: Sequence[Pack], folder: Path = CLEAN, tries: int = 4) -> None:
    """Get the clean photos that are not there yet. It stops when one cannot be downloaded."""

    def one(photo: str) -> None:
        target = folder / f"{photo}.jpg"
        if target.exists():
            return
        for attempt in range(1, tries + 1):
            try:
                request = urllib.request.Request(address(photo), headers=HEADERS)
                with urllib.request.urlopen(request, timeout=60) as answer:
                    data = answer.read()
                break
            except OSError:
                if attempt == tries:
                    raise
                time.sleep(2 * attempt)
        target.write_bytes(data)

    folder.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(one, [pack.photo for pack in packs]))


def cut_out(photo: Photo, label: str, margin: float = MARGIN) -> tuple[Photo, tuple[int, int]]:
    """The pack in a label line (class, middle x, middle y, width, height) and its corner."""
    height, width = photo.shape[:2]
    x, y, w, h = (float(value) for value in label.split()[1:])
    left = max(0, int((x - w / 2 - margin * w) * width))
    top = max(0, int((y - h / 2 - margin * h) * height))
    right = min(width, int((x + w / 2 + margin * w) * width))
    bottom = min(height, int((y + h / 2 + margin * h) * height))
    return photo[top:bottom, left:right], (left, top)


def mask_of(shape: tuple[int, ...], corner: tuple[int, int], outlines: list[Cutout]) -> Photo:
    """White where the pack is. All white when nobody knows the outline of this pack."""
    height, width = shape[:2]
    for outline in outlines:
        points = np.array(outline.outline) - corner
        low, high = points.min(0), points.max(0)
        inside = (low >= -2).all() and (high <= (width + 2, height + 2)).all()
        if inside and np.prod(high - low) > 0.6 * width * height:
            mask = np.zeros((height, width), np.uint8)
            cv2.fillPoly(mask, [points.astype(np.int32)], (255,))
            return mask
    return np.full((height, width), 255, np.uint8)


def crops(packs: Sequence[Pack], side: int = 288) -> list[tuple[Photo, Photo]]:
    """The picture and the mask of every pack. The longer side is at most `side` pixels."""
    outlines: dict[str, list[Cutout]] = {}
    for item in load():
        if item.cls == 0:
            outlines.setdefault(item.photo, []).append(item)

    def one(pack: Pack) -> tuple[Photo, Photo]:
        if pack.source == "clean":
            crop = read_photo(CLEAN / f"{pack.photo}.jpg")
            mask = np.full(crop.shape[:2], 255, np.uint8)
        else:
            labels = (DATA / "labels" / f"{pack.photo}.txt").read_text(encoding="utf-8")
            (file,) = (DATA / "images" / pack.photo).parent.glob(f"{Path(pack.photo).name}.*")
            crop, corner = cut_out(read_photo(file), labels.splitlines()[pack.box])
            mask = mask_of(crop.shape, corner, outlines.get(pack.photo, []))
        scale = min(1.0, side / max(crop.shape[:2]))
        size = (max(1, round(crop.shape[1] * scale)), max(1, round(crop.shape[0] * scale)))
        return (
            cv2.resize(crop, size, interpolation=cv2.INTER_AREA).astype(np.uint8),
            cv2.resize(mask, size, interpolation=cv2.INTER_NEAREST).astype(np.uint8),
        )

    with ThreadPoolExecutor(8) as pool:
        return list(pool.map(one, packs))


def folds(packs: Sequence[Pack], count: int = 5, seed: int = 0) -> list[int]:
    """The part of every photo. A pack number is in one part, and every part has every brand."""
    brand_of: dict[str, tuple[int, str]] = {}
    for pack in packs:
        rank = (-pack.cls, pack.source)
        brand_of[pack.number] = min(brand_of.get(pack.number, rank), rank)
    numbers = sorted(brand_of)
    random.Random(seed).shuffle(numbers)
    numbers.sort(key=lambda number: brand_of[number])  # Stable: the order in a brand is random.
    part = {number: place % count for place, number in enumerate(numbers)}
    return [part[pack.number] for pack in packs]
