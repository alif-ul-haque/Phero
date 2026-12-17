"""Find the outlines of single items, so that `phero_ml.mats` can put them on a mat (ML-03).

    python -m phero_ml.cutouts        # needs the training tools, about 30 minutes

The public datasets give only a box around an item. MobileSAM finds the outline inside the box. The
outlines are saved in configs/cutouts.jsonl.gz, so this has to run only once, and everybody makes
the same mats from them. The file holds no pictures: those stay in data/processed/detector/.
"""

import argparse
import csv
import gzip
import hashlib
import json
import random
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from phero_ml.boxes import Box
from phero_ml.labels import REJECT, LabelMap, load_label_map
from phero_ml.paths import CONFIGS, PROCESSED, RAW
from phero_ml.readers import read_dataset
from phero_ml.similar import read_photo

DATA = PROCESSED / "detector"
OUTLINES = CONFIGS / "cutouts.jsonl.gz"
NOT_PLASTIC = -1  # Paper, glass, sandals: things on the mat that must not get a box.

MIN_SIDE_PX = 96  # Smaller items would look blurred on the mat.
EDGE = 0.01  # An item at the edge of the photo is cut off.
MAX_SHARED = 0.05  # Share of the box that another item may cover.
MIN_FIT = 0.75  # How well the outline must fill the box that a person drew.
MIN_WHOLE = 0.90  # Share of the outline that must be one piece.

# How many items of each class to keep. Sachets are the main thing in Phero.
WANTED = {"train": 600, "val": 80, "test": 80}
WANTED_SACHETS = {"train": 1200, "val": 160, "test": 160}
SACHET = 0


@dataclass(frozen=True)
class Candidate:
    photo: str
    split: str
    cls: int
    box: Box


@dataclass(frozen=True)
class Cutout:
    photo: str  # Name in data/processed/detector/images/, without .jpg.
    split: str
    cls: int
    outline: tuple[tuple[int, int], ...]  # Pixels of that photo.


def shared(box: Box, other: Box) -> float:
    """Share of `box` that lies under `other`."""
    width = min(box.x1, other.x1) - max(box.x0, other.x0)
    height = min(box.y1, other.y1) - max(box.y0, other.y0)
    if width <= 0 or height <= 0:
        return 0.0
    return width * height / ((box.x1 - box.x0) * (box.y1 - box.y0))


def stands_alone(box: Box, others: Iterable[Box]) -> bool:
    """The whole item is in the photo and no other item is in its box."""
    inside = min(box.x0, box.y0) > EDGE and max(box.x1, box.y1) < 1 - EDGE
    return inside and all(shared(box, other) <= MAX_SHARED for other in others)


def candidates(raw: Path, data: Path, labels: LabelMap) -> list[Candidate]:
    """All items of the training set, and the things in the same photos that are not plastic."""
    split_of: dict[str, str] = {}
    with (data / "manifest.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            split_of[row["name"]] = row["split"]
    result = []
    for dataset in labels.sources:
        for photo in read_dataset(dataset, raw / dataset):
            digest = hashlib.sha256(photo.path.name.encode()).hexdigest()[:16]
            split = split_of.pop(f"{dataset}/{digest}", None)
            if split is None:
                continue  # Not used, or a second copy.
            for index, item in enumerate(photo.items):
                others = [o.box for i, o in enumerate(photo.items) if i != index]
                if item.box.usable and stands_alone(item.box, others):
                    target = labels.target(dataset, item.label)
                    cls = NOT_PLASTIC if target == REJECT else labels.classes.index(target)
                    result.append(Candidate(f"{dataset}/{digest}", split, cls, item.box))
    return result


def in_turns(items: Sequence[Candidate]) -> Iterator[Candidate]:
    """One item of every dataset after the other: the biggest dataset must not win."""
    queues: dict[str, list[Candidate]] = defaultdict(list)
    for item in sorted(items, key=lambda c: (c.photo, c.box.x0, c.box.y0)):
        queues[item.photo.split("/")[0]].append(item)
    for name, queue in queues.items():
        random.Random(name).shuffle(queue)
    while queues:
        for name in sorted(queues):
            yield queues[name].pop()
            if not queues[name]:
                del queues[name]


def outline_of(mask: np.ndarray, box: Box) -> tuple[tuple[int, int], ...] | None:
    """The outline of a mask, or None when it is not clearly the item in the box."""
    height, width = mask.shape
    shapes, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not shapes:
        return None
    areas = [cv2.contourArea(shape) for shape in shapes]
    largest = shapes[int(np.argmax(areas))]
    if max(areas) < MIN_WHOLE * sum(areas) or max(areas) == 0:
        return None
    x, y, w, h = cv2.boundingRect(largest)
    found = Box(x / width, y / height, (x + w) / width, (y + h) / height)
    both = shared(box, found) * (box.x1 - box.x0) * (box.y1 - box.y0)
    union = (box.x1 - box.x0) * (box.y1 - box.y0) + w * h / width / height - both
    if both / union < MIN_FIT:
        return None
    simple = cv2.approxPolyDP(largest, 1.0, True).reshape(-1, 2)
    return tuple((int(px), int(py)) for px, py in simple) if len(simple) >= 4 else None


def find_outlines(items: Sequence[Candidate], sam: Any, device: str) -> Iterator[Cutout]:
    """Ask MobileSAM item by item until there are enough of every class."""
    groups: dict[tuple[str, int], list[Candidate]] = defaultdict(list)
    for item in items:
        groups[item.split, item.cls].append(item)
    for (split, cls), group in sorted(groups.items()):
        wanted = (WANTED_SACHETS if cls == SACHET else WANTED)[split]
        found = tried = 0
        for item in in_turns(group):
            if found == wanted:
                break
            photo = read_photo(DATA / "images" / f"{item.photo}.jpg")
            height, width = photo.shape[:2]
            b = item.box
            corners = [b.x0 * width, b.y0 * height, b.x1 * width, b.y1 * height]
            if max(corners[2] - corners[0], corners[3] - corners[1]) < MIN_SIDE_PX:
                continue
            tried += 1
            masks = sam(photo, bboxes=[corners], verbose=False, device=device)[0].masks
            if masks is None:
                continue
            mask = masks.data[0].cpu().numpy().astype(np.uint8)
            outline = outline_of(mask, b)
            if outline is not None:
                found += 1
                yield Cutout(item.photo, split, cls, outline)
        print(f"{split} class {cls}: {found} of {wanted}, {tried} tried", flush=True)


def save(cutouts: Iterable[Cutout], path: Path = OUTLINES) -> None:
    lines = [
        json.dumps(
            [c.photo, c.split, c.cls, [v for p in c.outline for v in p]], separators=(",", ":")
        )
        for c in cutouts
    ]
    data = "".join(f"{line}\n" for line in lines).encode()
    path.write_bytes(gzip.compress(data, mtime=0))  # No date inside: same content, same file.


def load(path: Path = OUTLINES) -> list[Cutout]:
    cutouts = []
    for line in gzip.decompress(path.read_bytes()).decode().splitlines():
        photo, split, cls, flat = json.loads(line)
        cutouts.append(Cutout(photo, split, cls, tuple(zip(flat[::2], flat[1::2], strict=True))))
    return cutouts


def main() -> None:
    from ultralytics import SAM, settings

    from phero_ml.train_det import pick_device

    parser = argparse.ArgumentParser(description="Find the outlines of single items.")
    parser.add_argument("--weights", type=Path, default=Path("mobile_sam.pt"))
    parser.add_argument("--device", help="for example xpu:0, 0 (NVIDIA) or cpu")
    args = parser.parse_args()
    settings.update({"sync": False})  # Do not send usage numbers to Ultralytics.
    items = candidates(RAW, DATA, load_label_map())
    print(f"{len(items)} items stand alone", flush=True)
    cutouts = list(find_outlines(items, SAM(str(args.weights)), pick_device(args.device)))
    save(cutouts)
    print(f"{OUTLINES.name}: {OUTLINES.stat().st_size / 1e6:.1f} MB")
    print(Counter((c.split, c.cls) for c in cutouts))


if __name__ == "__main__":
    main()
