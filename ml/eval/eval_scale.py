"""Score the scale reader on drawn displays (ML-07, FR-VER-05).

    python eval/eval_scale.py        # from ml/, backend environment

We have no photos of real scales yet, so this draws displays with block digits. It can show that
the reader is careful. It cannot show how well it reads a real scale.
"""

import argparse
import asyncio
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from phero.application.ports.ml import ImageRef
from phero.config import Settings
from phero.domain.reason_codes import ReasonCode
from phero.domain.services.scale import check_scale
from phero.domain.values import Kg
from phero.infrastructure.ai.models import open_scale_reader

ML = Path(__file__).resolve().parents[1]
# Bars of a block digit: a top, b and c right, d bottom, e and f left, g middle.
BARS = {
    "0": "abcdef",
    "1": "bc",
    "2": "abdeg",
    "3": "abcdg",
    "4": "bcfg",
    "5": "acdfg",
    "6": "acdefg",
    "7": "abc",
    "8": "abcdefg",
    "9": "abcdfg",
}
# Background and digits in blue, green, red: LCD, red and green LED, light LCD, blue LCD.
COLOURS = (
    ((95, 150, 130), (25, 35, 30)),
    ((20, 20, 20), (40, 40, 240)),
    ((20, 25, 20), (80, 240, 90)),
    ((200, 205, 195), (30, 30, 30)),
    ((120, 60, 20), (240, 240, 240)),
)

type Photo = np.ndarray[Any, Any]


def draw_digit(
    photo: Photo, digit: str, x: int, y: int, height: int, thick: int, gap: float, ink: Any
) -> None:
    width, half = height // 2, height // 2
    ends = {
        "a": ((x, y), (x + width, y)),
        "g": ((x, y + half), (x + width, y + half)),
        "d": ((x, y + height), (x + width, y + height)),
        "f": ((x, y), (x, y + half)),
        "e": ((x, y + half), (x, y + height)),
        "b": ((x + width, y), (x + width, y + half)),
        "c": ((x + width, y + half), (x + width, y + height)),
    }
    for bar in BARS[digit]:
        start, end = (np.array(point, float) for point in ends[bar])
        along = (end - start) / np.linalg.norm(end - start)
        side = np.array([-along[1], along[0]]) * thick / 2
        start, end = start + along * thick * gap, end - along * thick * gap
        tip = along * thick / 2
        shape = [start, start + tip + side, end - tip + side, end, end - tip - side]
        shape.append(start + tip - side)
        cv2.fillPoly(photo, [np.array(shape).round().astype(np.int32)], ink)


def draw_scale(text: str, rng: np.random.Generator) -> bytes:
    """A photo of a display: coloured, a bit turned, blurred and noisy."""
    back, ink = COLOURS[int(rng.integers(len(COLOURS)))]
    height = int(rng.integers(90, 170))
    thick = max(6, int(height * rng.uniform(0.09, 0.16)))
    gap = float(rng.uniform(0.1, 0.7))
    step = int(height * 0.5 + thick * 2.4)
    width, tall = len(text.replace(".", "")) * step + 4 * thick + 60, height + 90
    display = np.full((tall, width, 3), back, np.uint8)
    x = 40 + thick
    for sign in text:
        if sign == ".":
            cv2.circle(display, (x - int(thick * 1.2), 45 + height), int(thick * 0.6), ink, -1)
        else:
            draw_digit(display, sign, x, 45, height, thick, gap, ink)
            x += step
    photo = np.full((900, 1200, 3), rng.integers(60, 200, 3), np.uint8)
    scale = rng.uniform(0.4, 0.85) * 1200 / width
    move = cv2.getRotationMatrix2D((width / 2, tall / 2), float(rng.uniform(-12, 12)), scale)
    move[:, 2] += [600 - width / 2, 450 - tall / 2]
    cv2.warpAffine(
        display,
        move,
        (1200, 900),
        dst=photo,
        borderMode=cv2.BORDER_TRANSPARENT,
        flags=cv2.INTER_AREA,
    )
    photo = np.asarray(cv2.GaussianBlur(photo, (0, 0), float(rng.uniform(0.5, 2))))
    noisy = np.clip(photo + rng.normal(0, 6, photo.shape), 0, 255).astype(np.uint8)
    return cv2.imencode(".jpg", noisy)[1].tobytes()


class Memory:
    """One photo in place of the app's object storage."""

    data = b""

    async def get(self, key: str) -> bytes:
        return self.data


def outcome(typed: Decimal, numbers: tuple[str, ...], tolerance: Decimal) -> str:
    check = check_scale(Kg(typed), numbers, tolerance=tolerance).check
    if not check.is_raised:
        return "confirmed"
    return "held" if check.code is ReasonCode.SCALE_MISMATCH else "not readable"


async def run(models: Path, count: int) -> dict[str, Any]:
    settings = Settings(models_dir=str(models))
    memory = Memory()
    reader = open_scale_reader(settings, memory)  # type: ignore[arg-type]
    rng = np.random.default_rng(7)
    honest: Counter[str] = Counter()
    cheating: Counter[str] = Counter()
    version = ""
    for number in range(count):
        kg = Decimal(int(rng.integers(100, 15000))).scaleb(-3)
        shown = kg if number % 2 else kg.quantize(Decimal("0.01"))
        memory.data = draw_scale(str(shown), rng)
        reading = await reader.read(ImageRef("scale", "0" * 64))
        version = reading.model_version
        typed = shown.quantize(Decimal("0.01"))
        more = (typed * Decimal(str(round(rng.uniform(1.2, 3), 2)))).quantize(Decimal("0.01"))
        honest[outcome(typed, reading.numbers, settings.scale_tolerance)] += 1
        cheating[outcome(more, reading.numbers, settings.scale_tolerance)] += 1
    return {
        "photos": "drawn displays, not real scales",
        "model": version,
        "conf_min": str(settings.scale_conf_min),
        "displays": count,
        "typed_weight_is_right": dict(honest),
        "typed_weight_is_20_to_200_percent_too_high": dict(cheating),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the scale reader on drawn displays")
    parser.add_argument("--models", type=Path, default=ML / "models")
    parser.add_argument("--count", type=int, default=400)
    parser.add_argument("--to", type=Path, default=ML / "reports" / "ML-07" / "scale.json")
    args = parser.parse_args()
    report = asyncio.run(run(args.models, args.count))
    args.to.parent.mkdir(parents=True, exist_ok=True)
    args.to.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
