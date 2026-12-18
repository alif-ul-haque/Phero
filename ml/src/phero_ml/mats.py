"""Make artificial photos of a full Phero mat, for stage 2 of the detector (ML-03).

    python -m phero_ml.mats        # after phero_ml.build, some minutes, no graphics card needed

77% of the public training photos show one item, but a mat shows many. Here we cut single items out
of those photos (configs/cutouts.jsonl.gz) and lay them on a drawn mat in their real size. We know
where every item lies, so the boxes are exact.

An item stays in its split: the test mats hold only items that training never saw. The same input
always gives the same mats. These are not real mat photos, and a score on them is not a score on
real ones.
"""

import argparse
import hashlib
import json
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import yaml

from phero_ml.cutouts import NOT_PLASTIC, SACHET, Cutout, load
from phero_ml.paths import PROCESSED, REPORTS
from phero_ml.similar import read_photo

type Photo = np.ndarray[Any, Any]

DATA = PROCESSED / "detector"
FOLDER = "mats"
COUNT = {"train": 4000, "val": 400, "test": 400}

MAT_MM = (594.0, 420.0)  # A2 (SRS 2.2).
MARGIN_MM = 12.0
PHOTO_PX = (1280, 960)
MAX_ITEMS = 40
MAX_COVERED = 0.40  # Of an item by the items on top of it. A person would not draw its box.

# Length of the longest side in millimetres. Estimated, not measured.
SIZE_MM = {
    NOT_PLASTIC: (60, 220),
    0: (50, 200),  # sachet_packet
    1: (120, 350),  # polythene_film
    2: (130, 260),  # pet_bottle
    3: (70, 140),  # cup_container
    4: (110, 220),  # straw_cutlery
    5: (30, 200),  # other_hard
}
SEE_THROUGH = {1, 2, 3}  # Classes that often let the mat shine through.

# Blue, green, red. The real mat is not printed yet, so we use many colours.
MAT_COLOURS = (
    (70, 140, 60),
    (235, 235, 235),
    (170, 110, 50),
    (120, 120, 120),
    (45, 45, 45),
    (120, 220, 235),
    (205, 190, 170),
)


@dataclass
class Scene:
    """A mat photo while we build it."""

    photo: Photo
    top: Photo  # For every pixel the number of the item on top, 0 is the mat.
    to_photo: Photo  # From millimetres on the mat to pixels.
    sizes: list[int] = field(default_factory=list)  # Pixels of every item before it was covered.
    visible: list[int] = field(default_factory=list)  # Pixels of every item that can be seen now.
    classes: list[int] = field(default_factory=list)


@dataclass(frozen=True)
class Piece:
    """An item cut out of its photo."""

    cls: int
    pixels: Photo
    mask: Photo
    length: float  # Longest side in pixels, also when the item lies diagonally.


def cut(item: Cutout, data: Path) -> Piece:
    photo = read_photo(data / "images" / f"{item.photo}.jpg")
    points = np.array(item.outline, np.int32)
    x, y, width, height = cv2.boundingRect(points)
    mask = np.zeros((height, width), np.uint8)
    cv2.fillPoly(mask, [points - (x, y)], 255)
    # The outermost pixels still show the old ground.
    mask = np.asarray(cv2.erode(mask, np.ones((3, 3), np.uint8)), np.uint8)
    length = max(cv2.minAreaRect(points)[1])
    return Piece(item.cls, photo[y : y + height, x : x + width], mask, length)


def choose(items: Sequence[Cutout], rng: np.random.Generator) -> list[Cutout]:
    """What lies on one mat: mostly sachets, sometimes one kind only, sometimes other things."""
    by_class: dict[int, list[Cutout]] = {}
    for item in items:
        by_class.setdefault(item.cls, []).append(item)
    plastic = sorted(cls for cls in by_class if cls != NOT_PLASTIC)
    weights = np.array([3.0 if cls == SACHET else 1.0 for cls in plastic])
    mix = rng.dirichlet(weights * 0.5)
    count = int(round(np.exp(rng.uniform(0, np.log(MAX_ITEMS)))))  # Small numbers more often.
    chosen = []
    for cls in rng.choice(plastic, size=count, p=mix):
        group = by_class[int(cls)]
        chosen.append(group[int(rng.integers(len(group)))])
    others = by_class.get(NOT_PLASTIC, [])
    if others and rng.random() < 0.4:
        for _ in range(int(rng.integers(1, 4))):
            chosen.append(others[int(rng.integers(len(others)))])
    return chosen


def draw_mat(rng: np.random.Generator) -> Photo:
    """The empty mat from above, 2 pixels per millimetre."""
    width, height = (round(side * 2) for side in MAT_MM)
    if rng.random() < 0.75:
        colour = np.array(MAT_COLOURS[int(rng.integers(len(MAT_COLOURS)))], float)
        colour += rng.normal(0, 12, 3)
    else:
        colour = rng.uniform(20, 240, 3)
    mat = np.full((height, width, 3), np.clip(colour, 0, 255), np.uint8)
    ink = (20, 20, 20) if colour.mean() > 110 else (235, 235, 235)
    if rng.random() < 0.25:
        step = int(rng.integers(40, 160))
        faint = tuple(int(c) for c in (0.85 * colour + 0.15 * np.array(ink)).clip(0, 255))
        for x in range(step, width, step):
            cv2.line(mat, (x, 0), (x, height), faint, 1)
        for y in range(step, height, step):
            cv2.line(mat, (0, y), (width, y), faint, 1)
    if rng.random() < 0.5:
        edge = int(rng.integers(8, 24))
        cv2.rectangle(
            mat, (edge, edge), (width - edge, height - edge), ink, int(rng.integers(1, 5))
        )
    if rng.random() < 0.75:  # The markers that the app looks for.
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        side = int(rng.integers(50, 90))
        far_x, far_y = width - side - 20, height - side - 20
        for number, (x, y) in enumerate(((20, 20), (far_x, 20), (far_x, far_y), (20, far_y))):
            marker = cv2.aruco.generateImageMarker(dictionary, number, side)
            mat[y - 8 : y + side + 8, x - 8 : x + side + 8] = 255
            mat[y : y + side, x : x + side] = marker[..., None]
    if rng.random() < 0.6:  # A bar of 10 cm.
        x, y = int(rng.integers(140, width - 360)), height - int(rng.integers(24, 40))
        cv2.rectangle(mat, (x, y), (x + 200, y + 8), ink, -1)
        cv2.putText(mat, "10 cm", (x + 206, y + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, ink, 1)
    if rng.random() < 0.4:
        place = (int(rng.integers(120, width - 300)), int(rng.integers(50, 80)))
        cv2.putText(mat, "PHERO", place, cv2.FONT_HERSHEY_DUPLEX, 1.3, ink, 2)
    return mat


def cloud(shape: tuple[int, int], cells: int, rng: np.random.Generator) -> Photo:
    """Soft random light and dark areas from -1 to 1."""
    small = rng.uniform(-1, 1, (cells, cells)).astype(np.float32)
    return np.asarray(
        cv2.resize(small, (shape[1], shape[0]), interpolation=cv2.INTER_CUBIC), np.float32
    )


def empty_scene(
    grounds: Sequence[Path], rng: np.random.Generator, mat: Photo | None = None
) -> Scene:
    """The mat on a floor or table, seen by a phone that is not held quite straight.

    Give `mat` to show the same mat again, as in a second photo at the same shop.
    """
    width, height = PHOTO_PX if rng.random() < 0.6 else PHOTO_PX[::-1]
    long, short = MAT_MM
    mat_w, mat_h = (long, short) if width > height else (short, long)
    fill = rng.uniform(0.75, 1.15)  # Above 1 the edges of the mat are outside the photo.
    scale = fill * min(width / mat_w, height / mat_h)
    middle = np.array([width, height]) / 2 + rng.normal(0, 0.015 * width, 2)
    angle = rng.normal(0, 0.06)
    turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    flat = np.array([[0, 0], [mat_w, 0], [mat_w, mat_h], [0, mat_h]], np.float32)
    corners = (flat - [mat_w / 2, mat_h / 2]) * scale @ turn.T + middle
    corners += rng.normal(0, 0.015 * width, (4, 2))
    to_photo = cv2.getPerspectiveTransform(flat, corners.astype(np.float32))

    mat = draw_mat(rng) if mat is None else mat
    if width < height:
        mat = np.ascontiguousarray(np.rot90(mat))
    pixels = np.diag([mat_w / mat.shape[1], mat_h / mat.shape[0], 1.0])
    if grounds:
        ground = read_photo(grounds[int(rng.integers(len(grounds)))])
        photo = cv2.resize(ground, (width, height), interpolation=cv2.INTER_LINEAR)
    else:
        photo = np.full((height, width, 3), 120, np.uint8)
    photo = cv2.warpPerspective(
        mat,
        to_photo @ pixels,
        (width, height),
        dst=photo.copy(),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_TRANSPARENT,
    )
    return Scene(np.asarray(photo, np.uint8), np.zeros((height, width), np.int16), to_photo)


def lay(scene: Scene, piece: Piece, rng: np.random.Generator) -> bool:
    """Lay one item on the mat. False when there is no room for it."""
    height, width = scene.top.shape
    rows, cols = piece.mask.shape
    for _ in range(12):
        where = _somewhere(scene, piece, rng)
        corners = np.array([[[0, 0]], [[cols, 0]], [[cols, rows]], [[0, rows]]], np.float32)
        placed = cv2.perspectiveTransform(corners, where).reshape(-1, 2)
        x0, y0 = np.floor(placed.min(axis=0)).astype(int) - 1
        x1, y1 = np.ceil(placed.max(axis=0)).astype(int) + 1
        if x0 < 0 or y0 < 0 or x1 > width or y1 > height:
            continue
        # Shrink first: warping a large picture to a small one would make it grainy.
        longest = float(np.linalg.norm(placed - np.roll(placed, 1, axis=0), axis=1).max())
        shrink = min(1.0, longest / max(rows, cols))
        small = (max(2, round(cols * shrink)), max(2, round(rows * shrink)))
        item = cv2.resize(piece.pixels, small, interpolation=cv2.INTER_AREA)
        shape = cv2.resize(piece.mask, small, interpolation=cv2.INTER_AREA)
        back = np.diag([cols / small[0], rows / small[1], 1.0])
        move = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], float) @ where @ back
        area = (int(x1 - x0), int(y1 - y0))
        shape = cv2.warpPerspective(shape, move, area, flags=cv2.INTER_LINEAR)
        solid = shape > 127
        window = scene.top[y0:y1, x0:x1]
        if solid.sum() < 60 or (covers := _covered(scene, window[solid])) is None:
            continue
        item = cv2.warpPerspective(
            item, move, area, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
        )
        _paint(scene, item, shape, (int(x0), int(y0)), piece.cls, rng)
        for number, hidden in covers.items():
            scene.visible[number - 1] -= hidden
        scene.sizes.append(int(solid.sum()))
        scene.visible.append(int(solid.sum()))
        scene.classes.append(piece.cls)
        window[solid] = len(scene.sizes)
        return True
    return False


def _somewhere(scene: Scene, piece: Piece, rng: np.random.Generator) -> Photo:
    """From a pixel of the cut-out to a pixel of the photo: random place, angle and size."""
    rows, cols = piece.mask.shape
    height, width = scene.top.shape
    mat_w, mat_h = MAT_MM if width > height else MAT_MM[::-1]
    size_mm = float(rng.uniform(*SIZE_MM[piece.cls]))
    angle = float(rng.uniform(0, 2 * np.pi))
    edge = MARGIN_MM + size_mm * 0.35
    x, y = (float(rng.uniform(edge, side - edge)) for side in (mat_w, mat_h))
    cos, sin = (f(angle) * size_mm / piece.length for f in (np.cos, np.sin))
    # Turned, but never mirrored: the letters on a pack would be wrong.
    turn = np.array([[cos, -sin, x], [sin, cos, y], [0, 0, 1]], float)
    centre = np.array([[1, 0, -cols / 2], [0, 1, -rows / 2], [0, 0, 1]], float)
    return np.asarray(scene.to_photo @ turn @ centre, float)


def _covered(scene: Scene, below: Photo) -> dict[int, int] | None:
    """Pixels that a new item hides of every item below, or None if one would disappear."""
    numbers, counts = np.unique(below, return_counts=True)
    covers = {int(n): int(c) for n, c in zip(numbers, counts, strict=True) if n}
    for number, hidden in covers.items():
        left = scene.visible[number - 1] - hidden
        if left < (1 - MAX_COVERED) * scene.sizes[number - 1]:
            return None
    return covers


def _paint(
    scene: Scene, item: Photo, shape: Photo, at: tuple[int, int], cls: int, rng: np.random.Generator
) -> None:
    """Shadow first, then the item with soft edges and the light of this photo."""
    x, y = at
    height, width = shape.shape
    away = int(rng.integers(0, 7))
    pad = 12
    wide = cv2.copyMakeBorder(shape, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    shadow = cv2.GaussianBlur(wide, (0, 0), float(rng.uniform(1.5, 5))).astype(np.float32) / 255
    top, left = y - pad + away, x - pad + away
    t0, l0 = max(0, top), max(0, left)
    t1, l1 = (
        min(scene.top.shape[0], top + wide.shape[0]),
        min(scene.top.shape[1], left + wide.shape[1]),
    )
    dark = (
        1 - float(rng.uniform(0.1, 0.5)) * shadow[t0 - top : t1 - top, l0 - left : l1 - left, None]
    )
    ground = scene.photo[t0:t1, l0:l1]
    ground[:] = (ground * dark).astype(np.uint8)

    alpha = cv2.GaussianBlur(shape, (3, 3), 0).astype(np.float32)[..., None] / 255
    if cls in SEE_THROUGH and rng.random() < 0.5:
        alpha = alpha * float(rng.uniform(0.6, 1.0))
    light = item.astype(np.float32) * float(rng.uniform(0.75, 1.25)) + float(rng.uniform(-12, 12))
    window = scene.photo[y : y + height, x : x + width]
    window[:] = np.clip(light * alpha + window * (1 - alpha), 0, 255).astype(np.uint8)


def finish(photo: Photo, rng: np.random.Generator) -> bytes:
    """Light, blur and noise of a phone camera."""
    shape = photo.shape[:2]
    lamp = (1 + rng.uniform(0, 0.25) * cloud(shape, int(rng.integers(2, 5)), rng))[..., None]
    colour = rng.normal(1, 0.05, 3).astype(np.float32)
    light: Photo = np.clip(photo.astype(np.float32) * lamp * colour / 255, 0, 1)
    picture: Photo = 255 * np.power(light, np.float32(rng.uniform(0.75, 1.4)))
    if rng.random() < 0.5:
        picture = np.asarray(cv2.GaussianBlur(picture, (0, 0), float(rng.uniform(0.4, 1.3))))
    picture = picture + rng.normal(0, rng.uniform(0.5, 6), picture.shape)
    quality = [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(70, 96))]
    return cv2.imencode(".jpg", np.clip(picture, 0, 255).astype(np.uint8), quality)[1].tobytes()


def boxes_of(scene: Scene) -> list[tuple[int, float, float, float, float]]:
    """Class and YOLO box around what can be seen of every plastic item."""
    height, width = scene.top.shape
    rows = []
    for number, cls in enumerate(scene.classes, start=1):
        if cls == NOT_PLASTIC:
            continue
        ys, xs = np.nonzero(scene.top == number)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        rows.append(
            (
                cls,
                float((x0 + x1) / 2 / width),
                float((y0 + y1) / 2 / height),
                float((x1 - x0) / width),
                float((y1 - y0) / height),
            )
        )
    return rows


def make(
    items: Sequence[Cutout], grounds: Sequence[Path], data: Path, rng: np.random.Generator
) -> tuple[bytes, list[tuple[int, float, float, float, float]]]:
    """One mat photo and its boxes."""
    scene = empty_scene(grounds, rng)
    for item in choose(items, rng):
        lay(scene, cut(item, data), rng)
    return finish(scene.photo, rng), boxes_of(scene)


def empty_photos(data: Path, split: str) -> list[Path]:
    """Photos without plastic: the floor or table around the mat."""
    lines = sorted(set((data / f"{split}.txt").read_text(encoding="utf-8").split()))
    names = [line.removeprefix("./images/").removesuffix(".jpg") for line in lines]
    return [
        data / "images" / f"{name}.jpg"
        for name in names
        if not name.startswith(f"{FOLDER}/")
        and not (data / "labels" / f"{name}.txt").read_text(encoding="utf-8")
    ]


def write(
    data: Path, cutouts: Sequence[Cutout], count: dict[str, int], seed: int = 0
) -> dict[str, Any]:
    """Make all mats, their lists and mats.yaml. Returns the numbers for the report."""
    for kind in ("images", "labels"):
        (data / kind / FOLDER).mkdir(parents=True, exist_ok=True)
        for old in (data / kind / FOLDER).iterdir():
            old.unlink()
    report: dict[str, Any] = {}
    digest = hashlib.sha256()
    for number, (split, total) in enumerate(count.items()):
        items = [item for item in cutouts if item.split == split]
        grounds = empty_photos(data, split)

        def one(
            index: int,
            split: str = split,
            number: int = number,
            items: list[Cutout] = items,
            grounds: list[Path] = grounds,
        ) -> list[int]:
            photo, boxes = make(items, grounds, data, np.random.default_rng([seed, number, index]))
            name = f"{split}-{index:05d}"
            text = "".join(
                f"{cls} " + " ".join(f"{v:.6f}" for v in box) + "\n" for cls, *box in boxes
            )
            (data / "images" / FOLDER / f"{name}.jpg").write_bytes(photo)
            (data / "labels" / FOLDER / f"{name}.txt").write_text(
                text, encoding="utf-8", newline="\n"
            )
            return [cls for cls, *_ in boxes]

        with ThreadPoolExecutor() as pool:
            found = list(pool.map(one, range(total)))
        for index, classes in enumerate(found):
            digest.update(f"{split}-{index}:{classes}\n".encode())
        lines = "".join(f"./images/{FOLDER}/{split}-{i:05d}.jpg\n" for i in range(total))
        (data / f"{FOLDER}_{split}.txt").write_text(lines, encoding="utf-8", newline="\n")
        counts = Counter(cls for classes in found for cls in classes)
        report[split] = {
            "mats": total,
            "different_items": len(items),
            "items": sum(counts.values()),
            "items_per_mat_median": float(np.median([len(classes) for classes in found])),
            "items_per_mat_most": max(len(classes) for classes in found),
            "per_class": {str(cls): counts[cls] for cls in sorted(counts)},
        }
        print(f"{split}: {total} mats, {sum(counts.values())} items", flush=True)
    config = yaml.safe_load((data / "merged.yaml").read_text(encoding="utf-8"))
    for split in ("train", "val"):
        config[split] = [f"{split}.txt", f"{FOLDER}_{split}.txt"]
    (data / f"{FOLDER}.yaml").write_text(
        yaml.safe_dump(config, sort_keys=False), encoding="utf-8", newline="\n"
    )
    return report | {"sha256": digest.hexdigest()}


def main() -> None:
    parser = argparse.ArgumentParser(description="Make artificial mat photos.")
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--report", type=Path, default=REPORTS / "ML-03" / "mats.json")
    args = parser.parse_args()
    report = write(args.data, load(), COUNT)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
