"""Score the detector as the app uses it: same code, same ONNX file, one confidence limit (E1).

    python eval/eval_det.py                          # from ml/, backend environment

mAP tells how good a model is over all confidence limits. The app has one limit, and a shopkeeper
sees items that are right, missing or invented. The best limit is chosen on the validation photos
and then used once on the test photos.
"""

import argparse
import asyncio
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from phero.application.ports.ml import Detection, ImageRef
from phero.config import Settings
from phero.domain.model.verification import DetectorClass
from phero.infrastructure.ai.models.detector import OnnxDetector, open_model

ML = Path(__file__).resolve().parents[1]
DATA = ML.parent / "data" / "processed" / "detector"
CLASSES = tuple(DetectorClass)
LIMITS = tuple(step / 100 for step in range(10, 75, 5))
MIN_OVERLAP = 0.5

Corners = tuple[float, float, float, float]


@dataclass(frozen=True)
class Item:
    cls: str
    box: Corners
    conf: float = 1.0


@dataclass(frozen=True)
class Photo:
    dataset: str
    truth: tuple[Item, ...]
    found: tuple[Item, ...]


def overlap(a: Corners, b: Corners) -> float:
    """Shared area divided by the area of both."""
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    both = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1])
    return width * height / (both - width * height)


def mark(photo: Photo, limit: float) -> Iterable[tuple[str, str, str]]:
    """What happened to every item: (right | wrong class | invented | missed, true, found)."""
    left = list(photo.truth)
    for item in sorted(photo.found, key=lambda item: -item.conf):
        if item.conf < limit:
            break
        near = [real for real in left if overlap(item.box, real.box) >= MIN_OVERLAP]
        if not near:
            yield "invented", "", item.cls
            continue
        # An item of the same class first, then the one that fits best.
        real = max(near, key=lambda real: (real.cls == item.cls, overlap(item.box, real.box)))
        left.remove(real)
        yield ("right" if real.cls == item.cls else "wrong class"), real.cls, item.cls
    for real in left:
        yield "missed", real.cls, ""


def share(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def score(photos: Sequence[Photo], limit: float) -> dict[str, Any]:
    events = [event for photo in photos for event in mark(photo, limit)]
    marks = Counter(kind for kind, _, _ in events)
    right, real = marks["right"], sum(len(photo.truth) for photo in photos)
    found = right + marks["wrong class"] + marks["invented"]
    return {
        "photos": len(photos),
        "items": real,
        "found_and_right": share(right, real),
        "wrong_class": share(marks["wrong class"], real),
        "missed": share(marks["missed"], real),
        "of_its_boxes_right": share(right, found),
        "f1": share(2 * right, found + real),
    }


def per_class(photos: Sequence[Photo], limit: float) -> dict[str, Any]:
    """For every true class: what the detector called it."""
    called: dict[str, Counter[str]] = defaultdict(Counter)
    for photo in photos:
        for kind, true, found in mark(photo, limit):
            called[true or "nothing there"][found if kind != "missed" else "missed"] += 1
    return {name: dict(called[name].most_common()) for name in sorted(called)}


def read_truth(file: Path) -> tuple[Item, ...]:
    items = []
    for line in file.read_text(encoding="utf-8").splitlines():
        number, *values = line.split()
        x, y, width, height = (float(value) for value in values)
        box = (x - width / 2, y - height / 2, x + width / 2, y + height / 2)
        items.append(Item(CLASSES[int(number)].value, box))
    return tuple(items)


class Disk:
    """The photos of one folder, in place of the app's object storage."""

    async def get(self, key: str) -> bytes:
        return (DATA / key).read_bytes()


def to_item(found: Detection) -> Item:
    box = found.box
    return Item(found.cls.value, (box.x1, box.y1, box.x2, box.y2), found.conf)


async def look(detector: OnnxDetector, split: str) -> list[Photo]:
    """Run the detector once on every photo of a split, with a very low limit."""
    photos = []
    lines = (DATA / f"{split}.txt").read_text(encoding="utf-8").split()
    for line in lines:
        key = line.removeprefix("./")
        label = DATA / Path(key.replace("images/", "labels/", 1)).with_suffix(".txt")
        result = await detector.detect(ImageRef(key, "0" * 64))
        found = tuple(to_item(item) for item in result.items)
        photos.append(Photo(key.split("/")[1], read_truth(label), found))
    print(f"{split}: {len(photos)} photos", flush=True)
    return photos


def report(photos: Sequence[Photo], limit: float) -> dict[str, Any]:
    parts = {"all": list(photos)}
    for photo in photos:
        parts.setdefault(photo.dataset, []).append(photo)
    return {name: score(part, limit) for name, part in parts.items()}


async def run(model_file: Path, threads: int) -> dict[str, Any]:
    model = open_model(model_file, threads=threads)
    detector = OnnxDetector(Disk(), model, conf_min=min(LIMITS))  # type: ignore[arg-type]
    val = await look(detector, "val")
    limits = {limit: score(val, limit) for limit in LIMITS}
    best = max(LIMITS, key=lambda limit: limits[limit]["f1"])
    in_app = float(Settings.model_fields["det_conf_min"].default)
    test = await look(detector, "test")
    return {
        "model": model.version,
        "min_overlap": MIN_OVERLAP,
        "val_per_limit": {f"{limit:.2f}": limits[limit] for limit in LIMITS},
        "best_limit_on_val": best,
        "limit_in_app": in_app,
        "test_at_best_limit": report(test, best),
        "test_at_app_limit": report(test, in_app),
        "test_classes_at_app_limit": per_class(test, in_app),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the detector as the app uses it")
    parser.add_argument("--model", type=Path, default=ML / "models" / "detector" / "model.onnx")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--to", type=Path, default=ML / "reports" / "ML-03" / "in_app.json")
    args = parser.parse_args()
    result = asyncio.run(run(args.model, args.threads))
    args.to.parent.mkdir(parents=True, exist_ok=True)
    args.to.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: result[key] for key in result if key != "val_per_limit"}, indent=2))


if __name__ == "__main__":
    main()
