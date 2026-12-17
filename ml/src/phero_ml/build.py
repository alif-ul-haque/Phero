"""Turn the downloaded datasets into one training set for the detector (ML-01).

    python -m phero_ml.build

Reads data/raw/, writes data/processed/detector/ in YOLO format and the numbers to
ml/reports/ML-01/stats.json. The same input always gives the same result.
"""

import argparse
import csv
import hashlib
import json
import math
import shutil
from collections import Counter, defaultdict
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import numpy as np
import yaml

from phero_ml.boxes import Box
from phero_ml.labels import REJECT, SKIP_PHOTO, LabelMap, load_label_map
from phero_ml.paths import PROCESSED, RAW, REPORTS
from phero_ml.readers import RawPhoto, read_dataset
from phero_ml.sessions import join, name_sessions
from phero_ml.similar import black_share, close_pairs, fingerprint, read_photo
from phero_ml.split import check_no_leak, split_sessions

BASELINE = "plasticvision_bd"  # Experiment E1 compares the merged set with this one alone.
COPY_BITS = 10  # Up to this distance two photos are the same photo: keep one.
SCENE_BITS = 36  # Up to this distance they show the same scene: keep them in one split.
# Measured on the finished set: the closest two photos of different datasets differ in 33 bits. A
# few different scenes are therefore kept together, which does no harm.
EMPTY_SHARE = 0.10  # Photos without any of our classes, as a share of the photos with one.
RARE_SHARE = 0.20  # Classes in fewer photos than this are shown more often in training.
MAX_REPEAT = 3
MAX_SIDE = 1280  # Larger photos are made smaller: training uses 640 to 960 pixels.


@dataclass(frozen=True)
class Photo:
    raw: RawPhoto
    boxes: tuple[tuple[int, Box], ...]  # Class index and place.
    session: str = ""
    split: str = ""

    @property
    def classes(self) -> set[int]:
        return {index for index, _ in self.boxes}

    @property
    def name(self) -> str:
        """Short and unique. Original names are long and can hold any character."""
        digest = hashlib.sha256(self.raw.path.name.encode()).hexdigest()[:16]
        return f"{self.raw.dataset}/{digest}"


def convert(raw: RawPhoto, labels: LabelMap) -> Photo | None:
    """Apply the label map. None: leave the photo out."""
    boxes = []
    for item in raw.items:
        target = labels.target(raw.dataset, item.label)
        if target == SKIP_PHOTO:
            return None
        if target != REJECT and item.box.usable:
            boxes.append((labels.classes.index(target), item.box))
    return Photo(raw, tuple(dict.fromkeys(boxes)))


def one_per_original(photos: Sequence[RawPhoto]) -> list[RawPhoto]:
    """Keep one of the turned and recoloured copies that some datasets add to every photo.

    Training makes its own copies. Turning leaves black corners, in PlasticVision-BD even inside
    the box, and a detector would learn "black corner means plastic". So keep the copy with the
    least black. Two different photos can share a name such as IMG_0431, so only the copies
    inside one folder count.
    """
    copies: dict[tuple[str, Path, str], list[RawPhoto]] = defaultdict(list)
    for photo in sorted(photos, key=lambda p: p.path.as_posix()):
        copies[photo.dataset, photo.path.parent, photo.original].append(photo)

    def best(group: list[RawPhoto]) -> RawPhoto:
        if len(group) == 1:
            return group[0]
        return min(group, key=lambda p: black_share(read_photo(p.path)))

    with ThreadPoolExecutor() as pool:
        return list(pool.map(best, copies.values()))


def limit_empty(photos: Sequence[Photo], share: float = EMPTY_SHARE) -> list[Photo]:
    """Some photos without plastic teach the detector what to ignore; too many make it blind."""
    useful = [photo for photo in photos if photo.boxes]
    empty = sorted((p for p in photos if not p.boxes), key=lambda p: p.name.split("/")[1])
    return useful + empty[: round(share * len(useful))]


def repeats(photos: Sequence[Photo]) -> list[int]:
    """How often each training photo is shown per round, so rare classes are seen enough."""
    counts = Counter(index for photo in photos for index in photo.classes)
    factor = {
        index: min(MAX_REPEAT, max(1.0, math.sqrt(RARE_SHARE * len(photos) / count)))
        for index, count in counts.items()
    }
    return [round(max((factor[i] for i in photo.classes), default=1)) for photo in photos]


def write_photo(photo: Photo, out: Path) -> None:
    image = out / "images" / f"{photo.name}.jpg"
    label = out / "labels" / f"{photo.name}.txt"
    pixels = read_photo(photo.raw.path)
    scale = MAX_SIDE / max(pixels.shape[:2])
    if scale < 1 or photo.raw.path.suffix.lower() not in {".jpg", ".jpeg"}:
        if scale < 1:
            pixels = np.asarray(
                cv2.resize(pixels, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA),
                dtype=np.uint8,
            )
        image.write_bytes(cv2.imencode(".jpg", pixels, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tobytes())
    else:
        shutil.copyfile(photo.raw.path, image)
    rows = [
        f"{index} " + " ".join(f"{value:.6f}" for value in box.to_yolo())
        for index, box in photo.boxes
    ]
    label.write_text("".join(f"{row}\n" for row in rows), encoding="utf-8", newline="\n")


def prepare(
    raw: Sequence[RawPhoto], labels: LabelMap
) -> tuple[list[Photo], dict[str, Counter[str]]]:
    """Everything except writing the files. Also counts what was left out, and why."""
    log: dict[str, Counter[str]] = defaultdict(Counter)
    for photo in raw:
        log[photo.dataset]["files"] += 1
    unique = one_per_original(raw)
    for photo in unique:
        log[photo.dataset]["originals"] += 1

    with ThreadPoolExecutor() as pool:
        hashes = np.array(list(pool.map(lambda p: fingerprint(read_photo(p.path)), unique)))
    dropped: set[int] = set()
    alike = []
    for i, j, distance in close_pairs(hashes, SCENE_BITS):
        if distance <= COPY_BITS and i not in dropped:
            dropped.add(j)
        alike.append((i, j))
    sessions = join(name_sessions(unique), alike)

    photos = []
    for index, photo in enumerate(unique):
        counts = log[photo.dataset]
        if index in dropped:
            counts["left out: same photo again"] += 1
        elif (converted := convert(photo, labels)) is None:
            counts["left out: unclear class"] += 1
        elif not converted.boxes and all(
            labels.target(photo.dataset, item.label) != REJECT for item in photo.items
        ):
            counts["left out: no labels"] += 1  # We cannot know that nothing is there.
        else:
            photos.append(replace(converted, session=sessions[index]))

    kept = limit_empty(photos)
    for photo_ in photos:
        log[photo_.raw.dataset]["left out: enough photos without plastic"] += 1
    for photo_ in kept:
        log[photo_.raw.dataset]["left out: enough photos without plastic"] -= 1

    where = split_sessions(
        [p.session for p in kept],
        [[(p.raw.dataset, "photo"), *((p.raw.dataset, c) for c in p.classes)] for p in kept],
    )
    result = sorted((replace(p, split=where[p.session]) for p in kept), key=lambda p: p.name)
    check_no_leak([p.session for p in result], [p.split for p in result])
    return result, log


def statistics(
    photos: Sequence[Photo], log: dict[str, Counter[str]], labels: LabelMap
) -> dict[str, object]:
    def boxes(rows: Sequence[Photo]) -> dict[str, int]:
        counts = Counter(index for photo in rows for index, _ in photo.boxes)
        return {name: counts[index] for index, name in enumerate(labels.classes)}

    splits = {}
    for split in ("train", "val", "test"):
        rows = [p for p in photos if p.split == split]
        splits[split] = {
            "photos": len(rows),
            "photos_without_our_classes": sum(not p.boxes for p in rows),
            "sessions": len({p.session for p in rows}),
            "boxes": boxes(rows),
            "photos_per_dataset": dict(sorted(Counter(p.raw.dataset for p in rows).items())),
        }
    sizes = Counter(p.session for p in photos)
    return {
        "datasets": {
            key: {reason: n for reason, n in counts.items() if n}
            | {"used": sum(p.raw.dataset == key for p in photos)}
            for key, counts in sorted(log.items())
        },
        "photos": len(photos),
        "boxes": boxes(photos),
        "sessions": len(sizes),
        "largest_session": max(sizes.values(), default=0),
        "splits": splits,
        "settings": {
            "copy_bits": COPY_BITS,
            "scene_bits": SCENE_BITS,
            "empty_share": EMPTY_SHARE,
            "rare_share": RARE_SHARE,
            "max_repeat": MAX_REPEAT,
            "max_side": MAX_SIDE,
        },
    }


def write(photos: Sequence[Photo], out: Path, labels: LabelMap) -> str:
    """Write the training set and return the checksum of its photo list."""
    shutil.rmtree(out, ignore_errors=True)
    for dataset in {p.raw.dataset for p in photos}:
        (out / "images" / dataset).mkdir(parents=True)
        (out / "labels" / dataset).mkdir(parents=True)
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda p: write_photo(p, out), photos))

    def save_list(name: str, rows: Sequence[str]) -> None:
        text = "".join(f"./images/{row}.jpg\n" for row in rows)
        (out / f"{name}.txt").write_text(text, encoding="utf-8", newline="\n")

    for split in ("train", "val", "test"):
        for prefix, only in (("", None), ("baseline_", BASELINE)):
            if split == "test" and only:
                continue  # Both models get the same exam: test.txt.
            rows = [p for p in photos if p.split == split and only in (None, p.raw.dataset)]
            times = repeats(rows) if split == "train" else [1] * len(rows)
            save_list(
                f"{prefix}{split}",
                [p.name for p, n in zip(rows, times, strict=True) for _ in range(n)],
            )
    for name, prefix in (("merged", ""), ("baseline", "baseline_")):
        config = {  # Without `path`, YOLO looks next to this file, so the folder can move.
            "train": f"{prefix}train.txt",
            "val": f"{prefix}val.txt",
            "test": "test.txt",
            "names": dict(enumerate(labels.classes)),
        }
        (out / f"{name}.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")

    manifest = out / "manifest.csv"
    with manifest.open("w", encoding="utf-8", newline="") as file:
        table = csv.writer(file, lineterminator="\n")
        table.writerow(["name", "split", "session", "source_file"])
        for p in photos:
            table.writerow([p.name, p.split, p.session, p.raw.path.name])
    return hashlib.sha256(manifest.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the training set for the detector.")
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--out", type=Path, default=PROCESSED / "detector")
    parser.add_argument("--report", type=Path, default=REPORTS / "ML-01" / "stats.json")
    args = parser.parse_args()

    labels = load_label_map()
    raw = []
    for dataset in labels.sources:
        print(f"reading {dataset}", flush=True)
        raw += read_dataset(dataset, args.raw / dataset)
    print(f"comparing {len(raw)} photos", flush=True)
    photos, log = prepare(raw, labels)
    print(f"writing {len(photos)} photos", flush=True)
    manifest = write(photos, args.out, labels)
    stats = statistics(photos, log, labels) | {"manifest_sha256": manifest}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
