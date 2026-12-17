"""Score brand reading on real packs, with the code of the app (ML-05, FR-BRD-02).

    python eval/eval_ocr.py        # from ml/, backend environment

`ocr_packs.csv` lists 270 sachets from the public photos, with the brand that a reader can see.
Many have no readable name. The settings were chosen on the `dev` packs, so only `test` counts.
The names in `ocr_lexicon.csv` are for this test. They are not the lexicon of the app.
"""

import argparse
import asyncio
import csv
import json
import statistics
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID, uuid5

from phero.application.ports.ml import Box, Detection, ImageRef
from phero.config import Settings
from phero.domain.model.verification import DetectorClass
from phero.infrastructure.ai.models.ocr import open_reader
from phero.infrastructure.ai.tools.brand_names import Spelling, read_lexicon, spellings
from phero.infrastructure.ai.tools.brands import OcrBrandRecognizer, OcrLimits

ML = Path(__file__).resolve().parents[1]
DATA = ML.parent / "data" / "processed" / "detector"


@dataclass(frozen=True)
class Pack:
    part: str
    photo: str
    box: int
    brand: str  # Empty: nobody can tell.
    script: str  # The letters of the visible name: latin, bangla or empty.


def read_packs(file: Path) -> list[Pack]:
    with file.open(encoding="utf-8", newline="") as rows:
        return [
            Pack(row["part"], row["photo"], int(row["box"]), row["brand_key"], row["script"])
            for row in csv.DictReader(rows)
        ]


def score(packs: Sequence[Pack], named: Sequence[str]) -> dict[str, Any]:
    """`named` is what the reader said for each pack, empty for unknown."""
    pairs = list(zip(packs, named, strict=True))
    latin = [(pack, name) for pack, name in pairs if pack.script == "latin"]
    bangla = [(pack, name) for pack, name in pairs if pack.script == "bangla"]
    right = sum(name == pack.brand for pack, name in pairs if name)
    return {
        "packs": len(pairs),
        "latin_name_visible": len(latin),
        "latin_named_right": sum(name == pack.brand for pack, name in latin),
        "bangla_name_visible": len(bangla),
        "bangla_named_right": sum(name == pack.brand for pack, name in bangla),
        "named": sum(1 for name in named if name),
        "named_wrong": sum(1 for name in named if name) - right,
    }


class Names:
    def __init__(self, known: list[Spelling]) -> None:
        self._known = known

    async def load(self) -> list[Spelling]:
        return self._known


class Disk:
    async def get(self, key: str) -> bytes:
        return (DATA / key).read_bytes()


def locate(pack: Pack) -> tuple[ImageRef, Detection]:
    (file,) = (DATA / "images").glob(f"{pack.photo}.*")
    line = (DATA / "labels" / f"{pack.photo}.txt").read_text(encoding="utf-8").splitlines()
    x, y, width, height = (float(value) for value in line[pack.box].split()[1:])
    edges = (x - width / 2, y - height / 2, x + width / 2, y + height / 2)
    box = Box(*(min(max(edge, 0.0), 1.0) for edge in edges))
    key = file.relative_to(DATA).as_posix()
    return ImageRef(key, "0" * 64), Detection(DetectorClass.SACHET_PACKET, 1.0, box)


async def run(model: Path, threads: int) -> dict[str, Any]:
    keys = {uuid5(UUID(int=0), key): key for key in read_lexicon(ML / "eval" / "ocr_lexicon.csv")}
    names = read_lexicon(ML / "eval" / "ocr_lexicon.csv")
    known = [item for brand, key in keys.items() for item in spellings(brand, names[key])]
    limits = OcrLimits(
        match_min=float(Settings.model_fields["ocr_match_min"].default),
        conf_min=float(Settings.model_fields["ocr_conf_min"].default),
        budget_s=60,
    )
    reader = open_reader(model, threads=threads)
    recognizer = OcrBrandRecognizer(Disk(), reader, Names(known), limits=limits)  # type: ignore[arg-type]
    packs = read_packs(ML / "eval" / "ocr_packs.csv")
    named, seconds = [], []
    for pack in packs:
        image, item = locate(pack)
        start = time.perf_counter()
        (found,) = (await recognizer.recognize(image, [item])).predictions
        seconds.append(time.perf_counter() - start)
        named.append(keys[found.brand_id] if found.brand_id else "")
    parts = {}
    for part in ("dev", "test"):
        chosen = [index for index, pack in enumerate(packs) if pack.part == part]
        parts[part] = score([packs[i] for i in chosen], [named[i] for i in chosen])
    return {
        "model": reader.version,
        "match_min": limits.match_min,
        "conf_min": limits.conf_min,
        "seconds_per_pack": {
            "threads": threads,
            "median": round(statistics.median(seconds), 3),
            "p95": round(statistics.quantiles(seconds, n=20)[-1], 3),
        },
        **parts,
        "named": [
            {"photo": pack.photo, "box": pack.box, "true": pack.brand, "read": name}
            for pack, name in zip(packs, named, strict=True)
            if name
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score brand reading on real packs")
    parser.add_argument("--model", type=Path, default=ML / "models" / "brand-ocr")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--to", type=Path, default=ML / "reports" / "ML-05" / "brand_ocr.json")
    args = parser.parse_args()
    result = asyncio.run(run(args.model, args.threads))
    args.to.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    args.to.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
