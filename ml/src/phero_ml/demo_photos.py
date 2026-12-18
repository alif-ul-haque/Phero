"""Draw the clean demo pictures of the website: piles on the Phero mat and a shop scale.

    python -m phero_ml.demo_photos        # from ml/, backend environment, about 10 seconds

The packs are cut out of public photos with a known brand (`configs/demo_packs.csv`), the rest is
drawn. These pictures show how the app works. They are no test: never report accuracy on them.
"""

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from phero_ml.cutouts import Cutout, load
from phero_ml.displays import Photo, draw_number
from phero_ml.mats import DATA, MAT_MM, Piece, cut
from phero_ml.paths import CONFIGS, REPO

PX_PER_MM = 3
SIZE = (1280, 960)
COLUMNS, ROWS = 6, 4
PACK_MM = (84.0, 98.0)  # Longest side. Drawn a bit small, so that nothing lies on top of another.
OTHERS = 4  # Things without a brand on every mat: film, bottles and cups.

# The weight on the scale of every pile. The whole bag is weighed, the mat shows a part of it.
WEIGHTS = ("2.80", "1.95", "3.40", "2.40", "4.10", "2.60", "3.05", "1.75", "2.90", "3.15")
WRONG_KG = "5.20"  # Typed for the pile whose scale shows another weight.


@dataclass(frozen=True)
class Camera:
    """Where the phone is: the corners move a little, as a fraction of the picture."""

    seed: int
    tilt: float = 0.012
    light: float = 1.0


def draw_mat() -> Photo:
    """The clean Phero mat from above: light, with a grid, a name and four corner markers."""
    width, height = (round(side * PX_PER_MM) for side in MAT_MM)
    mat = np.full((height, width, 3), (236, 244, 240), np.uint8)
    for x in range(0, width, 30 * PX_PER_MM):
        cv2.line(mat, (x, 0), (x, height), (214, 228, 220), 2)
    for y in range(0, height, 30 * PX_PER_MM):
        cv2.line(mat, (0, y), (width, y), (214, 228, 220), 2)
    green = (95, 123, 15)
    cv2.rectangle(mat, (6, 6), (width - 7, height - 7), green, 8)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    side, edge = 36 * PX_PER_MM, 9 * PX_PER_MM
    far_x, far_y = width - side - edge, height - side - edge
    for number, (x, y) in enumerate(((edge, edge), (far_x, edge), (far_x, far_y), (edge, far_y))):
        marker = cv2.aruco.generateImageMarker(dictionary, number, side)
        mat[y - 12 : y + side + 12, x - 12 : x + side + 12] = 255
        mat[y : y + side, x : x + side] = marker[..., None]
    cv2.putText(
        mat, "PHERO", (width // 2 - 110, 62), cv2.FONT_HERSHEY_DUPLEX, 1.9, green, 4, cv2.LINE_AA
    )
    return mat


def put(mat: Photo, piece: Piece, at: tuple[float, float], size_mm: float, angle: float) -> None:
    """Lay one thing on the mat with a soft shadow. `at` is its middle in millimetres."""
    rows, cols = piece.mask.shape
    scale = size_mm * PX_PER_MM / piece.length
    side = int(size_mm * PX_PER_MM * 1.5)
    move = cv2.getRotationMatrix2D((cols / 2, rows / 2), angle, scale)
    move[:, 2] = move[:, 2] + side / 2 - np.array([cols, rows]) / 2
    how = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    item = cv2.warpAffine(piece.pixels, move, (side, side), flags=how)
    mask = cv2.warpAffine(piece.mask, move, (side, side), flags=how)
    alpha = cv2.GaussianBlur(mask, (3, 3), 0).astype(np.float32)[..., None] / 255
    shadow = np.roll(cv2.GaussianBlur(mask, (0, 0), 7), (8, 6), (0, 1)).astype(np.float32)
    x, y = (round(v * PX_PER_MM - side / 2) for v in at)
    x0, y0 = max(0, -x), max(0, -y)
    x1, y1 = min(side, mat.shape[1] - x), min(side, mat.shape[0] - y)
    window = mat[y + y0 : y + y1, x + x0 : x + x1]
    dark = window * (1 - 0.35 * shadow[y0:y1, x0:x1, None] / 255)
    inside = (slice(y0, y1), slice(x0, x1))
    window[:] = np.clip(item[inside] * alpha[inside] + dark * (1 - alpha[inside]), 0, 255)


def pile(packs: list[Cutout], others: list[Cutout], seed: int) -> Photo:
    """The mat with one thing in every square of a loose grid. The corners stay free."""
    rng = np.random.default_rng([seed, 11])
    free = [
        (column, row)
        for row in range(ROWS)
        for column in range(COLUMNS)
        if not (column in (0, COLUMNS - 1) and row in (0, ROWS - 1))
    ]
    things = [packs[int(i)] for i in rng.permutation(len(packs))[: len(free) - OTHERS]]
    things += [others[int(i)] for i in rng.permutation(len(others))[:OTHERS]]
    mat = draw_mat()
    cell = (MAT_MM[0] / COLUMNS, (MAT_MM[1] - 22) / ROWS)
    for place, thing in zip(rng.permutation(len(free)), things, strict=True):
        column, row = free[int(place)]
        middle = (
            (column + 0.5) * cell[0] + float(rng.uniform(-4, 4)),
            22 + (row + 0.5) * cell[1] + float(rng.uniform(-3, 3)),
        )
        put(mat, cut(thing, DATA), middle, float(rng.uniform(*PACK_MM)), float(rng.uniform(0, 360)))
    return mat


def shoot(flat: Photo, camera: Camera) -> Photo:
    """A picture of the mat on a wooden counter, nearly straight from above."""
    rng = np.random.default_rng([camera.seed, 12])
    width, height = SIZE
    counter = np.full((height, width, 3), (92, 132, 170), np.float32)
    grain = cv2.resize(rng.normal(0, 9, (height // 3, 12)).astype(np.float32), (width, height))
    photo = np.clip(counter + grain[..., None], 0, 255).astype(np.uint8)
    share = 0.94 * width / flat.shape[1]
    size = np.array([flat.shape[1], flat.shape[0]]) * share
    corners = np.array([[0, 0], [1, 0], [1, 1], [0, 1]]) * size + (np.array(SIZE) - size) / 2
    corners += rng.uniform(-camera.tilt, camera.tilt, (4, 2)) * width
    source = np.array([[0, 0], [1, 0], [1, 1], [0, 1]]) * [flat.shape[1], flat.shape[0]]
    move = cv2.getPerspectiveTransform(source.astype(np.float32), corners.astype(np.float32))
    cv2.warpPerspective(
        flat, move, SIZE, dst=photo, flags=cv2.INTER_AREA, borderMode=cv2.BORDER_TRANSPARENT
    )
    return np.asarray(
        np.clip(photo * camera.light + rng.normal(0, 1.5, photo.shape), 0, 255), np.uint8
    )


def draw_scale(text: str) -> Photo:
    """A shop scale that shows `text` kilograms."""
    photo = np.full((720, 960, 3), (92, 132, 170), np.uint8)
    cv2.rectangle(photo, (90, 60), (870, 660), (233, 236, 233), -1)
    cv2.rectangle(photo, (90, 60), (870, 660), (190, 196, 192), 6)
    cv2.rectangle(photo, (140, 90), (820, 330), (214, 218, 215), -1)
    cv2.rectangle(photo, (200, 385), (760, 600), (95, 150, 130), -1)
    cv2.rectangle(photo, (200, 385), (760, 600), (50, 70, 60), 6)
    draw_number(photo, text, 270, 425, 135, 17, 0.2, (25, 35, 30))
    cv2.putText(photo, "kg", (660, 575), cv2.FONT_HERSHEY_DUPLEX, 1.6, (25, 35, 30), 3)
    return photo


def save(path: Path, photo: Photo) -> None:
    path.write_bytes(cv2.imencode(".jpg", photo, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes())


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw the demo pictures of the website")
    parser.add_argument("--to", type=Path, default=REPO / "mockup" / "public" / "demo")
    args = parser.parse_args()
    args.to.mkdir(parents=True, exist_ok=True)

    everything = load()
    with (CONFIGS / "demo_packs.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    packs = [everything[int(row["cutout"])] for row in rows if row["brand_key"]]
    others = [everything[int(row["cutout"])] for row in rows if not row["brand_key"]]

    # Every case has its own pile. Two cases with one pile would block each other.
    cases = dict.fromkeys(range(1, len(WEIGHTS) + 1), "clean") | {9: "weight", 10: "blurred"}
    sets = []
    for number, kg in enumerate(WEIGHTS, start=1):
        case = cases[number]
        flat = pile(packs, others, number)
        photo = shoot(flat, Camera(number))
        save(args.to / f"mat-{number}.jpg", photo)
        save(args.to / f"scale-{number}.jpg", draw_scale(kg))
        row = {"id": f"pile-{number}", "kind": case, "mat": f"mat-{number}.jpg"}
        row |= {"scale": f"scale-{number}.jpg", "kg": kg}
        if case == "weight":
            row["kg"] = WRONG_KG
        if case == "blurred":
            blurred = cv2.GaussianBlur(photo, (0, 0), 9)
            save(args.to / f"mat-{number}-blurred.jpg", np.asarray(blurred, np.uint8))
            row |= {"mat": f"mat-{number}-blurred.jpg", "retake": f"mat-{number}.jpg"}
        sets.append(row)
        if number == 1:
            # The same pile, photographed again from another place and in other light.
            save(args.to / "mat-1-again.jpg", shoot(flat, Camera(101, tilt=0.02, light=0.86)))
            sets.append(row | {"id": "pile-1-again", "kind": "again", "mat": "mat-1-again.jpg"})
    text = json.dumps(sets, indent=2) + "\n"
    (args.to / "sets.json").write_text(text, encoding="utf-8", newline="\n")
    print(f"{len(sets)} demo sets in {args.to}")


if __name__ == "__main__":
    main()
