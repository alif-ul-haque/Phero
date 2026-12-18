"""Score the brand model, reading the pack, and both together (E2, ML-04, ML-05).

    python eval/eval_brand.py        # from ml/, backend environment, about 10 minutes

The answers of the brand model come from `phero_ml.train_brand test`: every street pack was judged
by a model that had not seen it. The text is read with the code of the app. As in the app, the
reader only gets the packs that the brand model leaves unknown.
"""

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from uuid import UUID, uuid5

import numpy as np
from eval_ocr import Disk, Names, locate
from eval_ocr import Pack as Place
from phero.config import Settings
from phero.infrastructure.ai.models.ocr import open_reader
from phero.infrastructure.ai.tools.brand_names import read_lexicon, spellings
from phero.infrastructure.ai.tools.brands import OcrBrandRecognizer, OcrLimits

from phero_ml.brands import BRANDS, CLASSES, OTHER, Pack, read_clean, read_street
from phero_ml.train_brand import RECIPE, RUNS, calibrated

ML = Path(__file__).resolve().parents[1]


async def read_all(packs: Sequence[Pack], model: Path, threads: int) -> list[str]:
    """What the text reader of the app says for each pack. "other" means nothing."""
    names = read_lexicon(ML / "eval" / "ocr_lexicon.csv")
    keys = {uuid5(UUID(int=0), key): key for key in names if key in BRANDS}
    known = [item for brand, key in keys.items() for item in spellings(brand, names[key])]
    limits = OcrLimits(
        match_min=float(Settings.model_fields["ocr_match_min"].default),
        conf_min=float(Settings.model_fields["ocr_conf_min"].default),
        budget_s=60,
    )
    reader = open_reader(model, threads=threads)
    recognizer = OcrBrandRecognizer(Disk(), reader, Names(known), limits=limits)  # type: ignore[arg-type]
    said = []
    for pack in packs:
        image, item = locate(Place("", pack.photo, pack.box, "", ""))
        (found,) = (await recognizer.recognize(image, [item])).predictions
        said.append(keys[found.brand_id] if found.brand_id else OTHER)
    return said


def count(truth: Sequence[str], said: Sequence[str]) -> dict[str, Any]:
    pairs = list(zip(truth, said, strict=True))
    branded = [(true, name) for true, name in pairs if true != OTHER]
    right = sum(true == name for true, name in branded)
    named = sum(name != OTHER for _, name in pairs)
    return {
        "branded_packs": len(branded),
        "named_right": right,
        "share_named_right": round(right / len(branded), 4),
        "branded_named_wrong": sum(name not in (OTHER, true) for true, name in branded),
        "other_packs": len(pairs) - len(branded),
        "other_given_a_brand": sum(t == OTHER and n != OTHER for t, n in pairs),
        "names_that_are_right": round(right / named, 4) if named else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the brand model together with the reader")
    parser.add_argument("--scores", type=Path, default=RUNS / f"cross_{RECIPE['model']}.npz")
    parser.add_argument("--reader", type=Path, default=ML / "models" / "brand-ocr")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--to", type=Path, default=ML / "reports" / "ML-04" / "with_reader.json")
    args = parser.parse_args()

    street = read_street()
    with np.load(args.scores) as saved:
        chance = calibrated(saved["scores"], street + read_clean())[: len(street)]
    conf_min = float(Settings.model_fields["brand_conf_min"].default)
    model = [CLASSES[row.argmax()] if row.max() >= conf_min else OTHER for row in chance]
    text = asyncio.run(read_all(street, args.reader, args.threads))
    both = [one if one != OTHER else two for one, two in zip(model, text, strict=True)]
    truth = [CLASSES[pack.cls] for pack in street]
    report = {
        "scores": args.scores.name,
        "conf_min": conf_min,
        "brand_model": count(truth, model),
        "text_reader": count(truth, text),
        "both": count(truth, both),
        "per_brand": {
            brand: {
                "packs": truth.count(brand),
                **{
                    name: sum(t == brand == s for t, s in zip(truth, said, strict=True))
                    for name, said in (("model", model), ("reader", text), ("both", both))
                },
            }
            for brand in BRANDS
        },
        "reader_names_on_other_packs": [
            {"photo": pack.photo, "box": pack.box, "read": name}
            for pack, true, name in zip(street, truth, text, strict=True)
            if name != OTHER and name != true
        ],
    }
    args.to.parent.mkdir(parents=True, exist_ok=True)
    text_out = json.dumps(report, indent=2)
    args.to.write_text(text_out + "\n", encoding="utf-8", newline="\n")
    print(text_out)


if __name__ == "__main__":
    main()
