"""Score the detector on real photos from another source with several plastic items (ML-08, E1).

    python eval/eval_taco.py                         # from ml/, backend environment
    python eval/eval_taco.py --model other.onnx --to reports/ML-08/taco_other.json

Our own test photos mostly show one item and come from the same datasets as the training photos.
TACO shows litter outdoors in many countries. It is still not our mat, but no photo of it was
used for training, so it is a fair way to compare two detectors.
"""

import argparse
import asyncio
import hashlib
import json
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from http.client import HTTPException
from pathlib import Path
from typing import Any

import cv2
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_det import (
    MIN_OVERLAP,
    ML,
    Corners,
    Item,
    Photo,
    overlap,
    per_class,
    score,
    share,
    to_item,
)
from phero.application.ports.ml import ImageRef
from phero.config import Settings
from phero.infrastructure.ai.models.detector import OnnxDetector, open_model

from phero_ml.download import HEADERS, sha256_of
from phero_ml.paths import CONFIGS, RAW

FOLDER = RAW / "taco"
CROWDS = (3, 4, 8)
SIZES = (0.03, 0.08, 0.12, 0.2)  # Longer side of an item. A sachet on our mat has about 0.12.


@dataclass(frozen=True)
class Scene:
    key: str
    url: str
    size: tuple[int, int]  # Width and height that the labels belong to.
    items: tuple[Item, ...]
    unclear: tuple[Corners, ...]


def read_scenes(labels: dict[str, Any], rules: dict[str, Any]) -> list[Scene]:
    """The photos with enough plastic items, and their boxes as parts of the photo."""
    ours = {label: cls for cls, names in rules["classes"].items() for label in names}
    names = {row["id"]: row["name"] for row in labels["categories"]}
    if unknown := (set(ours) | set(rules["unclear"])) - set(names.values()):
        raise ValueError(f"not a label of TACO: {', '.join(sorted(unknown))}")
    boxes = defaultdict(list)
    for row in labels["annotations"]:
        boxes[row["image_id"]].append((names[row["category_id"]], row["bbox"]))

    scenes = []
    for image in labels["images"]:
        width, height = image["width"], image["height"]
        items, unclear = [], []
        for label, (x, y, w, h) in boxes[image["id"]]:
            box = (x / width, y / height, (x + w) / width, (y + h) / height)
            if label in rules["unclear"]:
                unclear.append(box)
            elif label in ours:
                if max(w, h) / max(width, height) >= rules["min_side"]:
                    items.append(Item(ours[label], box))
                else:
                    unclear.append(box)
        if len(items) >= rules["min_items"]:
            key = f"{image['id']}.jpg"
            scenes.append(
                Scene(key, image["flickr_url"], (width, height), tuple(items), tuple(unclear))
            )
    return scenes


def inside(box: Corners, area: Corners) -> float:
    """The part of `box` that lies in `area`."""
    width = min(box[2], area[2]) - max(box[0], area[0])
    height = min(box[3], area[3]) - max(box[1], area[1])
    whole = (box[2] - box[0]) * (box[3] - box[1])
    return width * height / whole if width > 0 and height > 0 and whole > 0 else 0.0


def without_unclear(photo: Photo, unclear: tuple[Corners, ...]) -> Photo:
    """Drop the found boxes that belong to an item nobody can judge."""

    def counts(item: Item) -> bool:
        if any(overlap(item.box, real.box) >= MIN_OVERLAP for real in photo.truth):
            return True
        return all(inside(item.box, area) < MIN_OVERLAP for area in unclear)

    return replace(photo, found=tuple(item for item in photo.found if counts(item)))


def by_size(scenes: Sequence[Scene], photos: Sequence[Photo], limit: float) -> dict[str, Any]:
    """How many items of each size have a box of the right class."""
    real: Counter[str] = Counter()
    right: Counter[str] = Counter()
    for scene, photo in zip(scenes, photos, strict=True):
        width, height = scene.size
        for item in photo.truth:
            x1, y1, x2, y2 = item.box
            side = max((x2 - x1) * width, (y2 - y1) * height) / max(width, height)
            name = f"from {max((size for size in SIZES if size <= side), default=0):.2f}"
            real[name] += 1
            right[name] += any(
                found.conf >= limit
                and found.cls == item.cls
                and overlap(found.box, item.box) >= MIN_OVERLAP
                for found in photo.found
            )
    return {
        name: {"items": real[name], "found_and_right": share(right[name], real[name])}
        for name in sorted(real)
    }


def download(url: str, target: Path, *, tries: int = 6) -> None:
    """Get one file. The server of TACO often stops answering for a while, so try again."""
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    request = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(request, timeout=20) as reply:
                part.write_bytes(reply.read())
            part.replace(target)
            return
        except (OSError, HTTPException) as exc:
            if attempt == tries:
                raise SystemExit(f"{url}: {exc}. Run it again to go on from here.") from exc
            time.sleep(2 * attempt)


def problem_with(scene: Scene) -> str | None:
    """Why a downloaded photo cannot be used, or None."""
    photo = cv2.imread(str(FOLDER / scene.key), cv2.IMREAD_COLOR)  # Turned upright, as in the app.
    if photo is None:
        return "not a photo"
    height, width = photo.shape[:2]
    if abs(width / height - scene.size[0] / scene.size[1]) > 0.01:
        return f"{width}x{height}, but the labels are for {scene.size[0]}x{scene.size[1]}"
    return None


class Disk:
    async def get(self, key: str) -> bytes:
        return (FOLDER / key).read_bytes()


async def run(model_file: Path, threads: int) -> dict[str, Any]:
    rules = yaml.safe_load((CONFIGS / "taco.yaml").read_text(encoding="utf-8"))
    label_file = FOLDER / "annotations.json"
    download(rules["annotations"]["url"], label_file)
    if sha256_of(label_file) != rules["annotations"]["sha256"]:
        raise SystemExit(f"{label_file} is not the version we know")
    scenes = read_scenes(json.loads(label_file.read_text(encoding="utf-8")), rules)
    # A photo that cannot be downloaded stops the test: two models must see the same photos.
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda scene: download(scene.url, FOLDER / scene.key), scenes))
    print(f"{len(scenes)} photos are there", flush=True)
    skipped = {scene.key: why for scene in scenes if (why := problem_with(scene))}
    scenes = [scene for scene in scenes if scene.key not in skipped]
    if not scenes:
        raise SystemExit(f"no photo could be used: {skipped}")

    limit = float(Settings.model_fields["det_conf_min"].default)
    model = open_model(model_file, threads=threads)
    detector = OnnxDetector(Disk(), model, conf_min=limit)  # type: ignore[arg-type]
    photos = []
    for scene in scenes:
        result = await detector.detect(ImageRef(scene.key, "0" * 64))
        found = tuple(to_item(item) for item in result.items)
        photos.append(without_unclear(Photo("taco", scene.items, found), scene.unclear))
    digest = hashlib.sha256("".join(sha256_of(FOLDER / s.key) for s in scenes).encode())
    return {
        "model": model.version,
        "photos_sha256": digest.hexdigest(),
        "skipped": skipped,
        "min_overlap": MIN_OVERLAP,
        "limit_in_app": limit,
        **{
            f"{crowd} or more items": score([p for p in photos if len(p.truth) >= crowd], limit)
            for crowd in CROWDS
        },
        "by_size": by_size(scenes, photos, limit),
        "classes": per_class(photos, limit),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the detector on TACO photos")
    parser.add_argument("--model", type=Path, default=ML / "models" / "detector" / "model.onnx")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--to", type=Path, default=ML / "reports" / "ML-08" / "taco_s1.json")
    args = parser.parse_args()
    text = json.dumps(asyncio.run(run(args.model, args.threads)), indent=2)
    args.to.parent.mkdir(parents=True, exist_ok=True)
    args.to.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
