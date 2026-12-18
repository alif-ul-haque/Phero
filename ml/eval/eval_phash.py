"""Can the pile fingerprint tell a photo sent again from a new drop-off? (E4, part, FR-INT-02)

    python eval/eval_phash.py        # from ml/, backend environment, a few minutes

The fingerprint is the code of the app. The photos are drawn mats (as in `phero_ml.mats`) with
items cut out of the public test photos, because we have no real mat photos yet:

- `honest`: a new pile at the same shop, on the same mat.
- `reshot`: the same pile photographed again: other angle, distance, light and camera noise.
- `rearranged`: the same items, spread out again in new places.

Every photo is compared with all earlier photos, as the app does, and the smallest distance counts.
The thresholds are swept from 0 to 32. Drawn mats are not real photos: use this to see how the
fingerprint behaves, not as the catch rate in a shop.
"""

import argparse
import json
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from phero.config import Settings
from phero.infrastructure.ai.tools.mat import (
    Fingerprint,
    decode_photo,
    find_mat,
    fingerprint,
    hash_distance,
)

from phero_ml.cutouts import Cutout, load
from phero_ml.mats import (
    DATA,
    MAT_MM,
    Scene,
    choose,
    cut,
    draw_mat,
    empty_photos,
    empty_scene,
    finish,
    lay,
)

ML = Path(__file__).resolve().parents[1]
KINDS = ("honest", "reshot", "rearranged")
# The drawn camera of `phero_ml.mats` cuts off a corner of the mat in about half of the photos (it
# was made for the detector). Like a shopkeeper, we take the photo again until the mat is found.
RETAKES = 9


def has_markers(mat: np.ndarray) -> bool:
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    _, ids, _ = cv2.aruco.ArucoDetector(dictionary).detectMarkers(mat)
    return ids is not None and len(set(ids.ravel().tolist())) == 4


def shop_mat(shop: int) -> np.ndarray:
    """The mat of one shop. The real mat has its corner markers printed, so we take such a one."""
    tries = 0
    while not has_markers(mat := draw_mat(np.random.default_rng([shop, tries, 4]))):
        tries += 1
    return mat


def pile_on(mat: np.ndarray, items: Sequence[Cutout], pile: int, place: int) -> np.ndarray:
    """The mat from straight above with pile `pile` on it, laid out as `place`."""
    height, width = mat.shape[:2]
    to_pixels = np.diag([width / MAT_MM[0], height / MAT_MM[1], 1.0])
    scene = Scene(mat.copy(), np.zeros((height, width), np.int16), to_pixels)
    laying = np.random.default_rng([place, 1])
    for item in choose(items, np.random.default_rng([pile, 2])):
        lay(scene, cut(item, DATA), laying)
    return scene.photo


def shoot(flat: np.ndarray, ground: Path, camera: int) -> tuple[Fingerprint | None, int]:
    """A phone photo of the pile, and how many photos were taken again before the mat was found."""
    for retake in range(RETAKES + 1):
        rng = np.random.default_rng([camera, retake, 0])
        scene = empty_scene([ground], rng, mat=flat)
        photo = decode_photo(finish(scene.photo, rng))
        corners = find_mat(photo)
        if corners is not None:
            return fingerprint(photo, corners), retake
    return None, RETAKES


def distance(photo: Fingerprint, earlier: Sequence[Fingerprint]) -> int | None:
    """As the app: all four turns of the new pile against the stored value of earlier ones."""
    if not earlier:
        return None
    return min(hash_distance(turn, old.value) for turn in photo.turns for old in earlier)


def rates(found: Sequence[int | None], limit: int) -> float:
    return round(sum(d is not None and d <= limit for d in found) / len(found), 4)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sweep the pile fingerprint thresholds")
    parser.add_argument("--shops", type=int, default=4)
    parser.add_argument("--piles", type=int, default=50, help="honest drop-offs per shop")
    parser.add_argument("--to", type=Path, default=ML / "reports" / "E4" / "phash.json")
    args = parser.parse_args()

    items = [item for item in load() if item.split == "test"]
    grounds = empty_photos(DATA, "test")
    limits = {
        "block": int(Settings.model_fields["phash_block_max"].default),
        "hold": int(Settings.model_fields["phash_hold_max"].default),
        "min_covered": float(Settings.model_fields["mat_min_covered"].default),
    }

    flats, jobs = [], []
    for shop in range(args.shops):
        mat = shop_mat(shop)
        ground = grounds[shop * 7 % len(grounds)]
        for n in range(args.piles):
            pile = 1000 * shop + n
            flats += [(mat, pile, pile), (mat, pile, pile + 500_000)]
            jobs += [
                ("honest", len(flats) - 2, ground, pile),
                ("reshot", len(flats) - 2, ground, pile + 500_000),
                ("rearranged", len(flats) - 1, ground, pile + 900_000),
            ]
    with ThreadPoolExecutor() as pool:
        piles = list(pool.map(lambda f: pile_on(f[0], items, f[1], f[2]), flats))
        shots = list(pool.map(lambda job: shoot(piles[job[1]], job[2], job[3]), jobs))
    prints = [photo for photo, _ in shots]
    retakes = {
        kind: sum(r for (k, *_), (_, r) in zip(jobs, shots, strict=True) if k == kind)
        for kind in KINDS
    }

    skipped = {kind: {"no_mat": 0, "too_few_items": 0} for kind in KINDS}
    ok: list[Fingerprint | None] = []
    for (kind, *_), photo in zip(jobs, prints, strict=True):
        if photo is None:
            skipped[kind]["no_mat"] += 1
        elif photo.covered < limits["min_covered"]:
            skipped[kind]["too_few_items"] += 1
        ok.append(photo if photo is not None and photo.covered >= limits["min_covered"] else None)

    found: dict[str, list[int | None]] = {kind: [] for kind in KINDS}
    stored: list[Fingerprint] = []
    without_original = 0
    for at in range(0, len(jobs), len(KINDS)):  # Honest, reshot, rearranged of one pile.
        honest, *again = ok[at : at + len(KINDS)]
        if honest is not None:
            # An honest drop-off meets the honest ones before it, at all shops.
            found["honest"].append(distance(honest, stored))
            stored.append(honest)
    for at in range(0, len(jobs), len(KINDS)):
        honest, *again = ok[at : at + len(KINDS)]
        for kind, photo in zip(KINDS[1:], again, strict=True):
            if photo is None:
                continue
            if honest is None:  # The first photo was never stored, so nothing can match.
                without_original += 1
                continue
            # A photo sent again meets its original pile and every other honest drop-off.
            found[kind].append(distance(photo, stored))

    first = [d for d in found["honest"] if d is not None]
    report: dict[str, Any] = {
        "photos": {kind: len(found[kind]) for kind in KINDS},
        "skipped": skipped,
        "retakes": retakes,
        "again_but_first_photo_not_stored": without_original,
        "limits": limits,
        "at_the_limits": {
            kind: {
                "blocked": rates(found[kind], limits["block"]),
                "blocked_or_held": rates(found[kind], limits["hold"]),
            }
            for kind in KINDS
        },
        "distance_median": {
            kind: float(np.median([d for d in found[kind] if d is not None])) for kind in KINDS
        },
        "honest_compared_with_earlier": len(first),
        "sweep": [
            {"limit": limit} | {kind: rates(found[kind], limit) for kind in KINDS}
            for limit in range(33)
        ],
    }
    args.to.parent.mkdir(parents=True, exist_ok=True)
    args.to.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in report.items() if k != "sweep"}, indent=2))


if __name__ == "__main__":
    main()
