"""The scorer of the brand reader."""

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("phero", reason="needs the backend environment")
EVAL = Path(__file__).resolve().parents[1] / "eval"


def load() -> Any:
    spec = importlib.util.spec_from_file_location("eval_ocr", EVAL / "eval_ocr.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["eval_ocr"] = module  # dataclasses look their module up
    spec.loader.exec_module(module)
    return module


ev = load()


def test_wrong_names_are_counted_also_on_packs_without_a_name() -> None:
    packs = [
        ev.Pack("test", "a", 0, "lays", "latin"),
        ev.Pack("test", "b", 0, "pran", "latin"),
        ev.Pack("test", "c", 0, "ruchi", "bangla"),
        ev.Pack("test", "d", 0, "", ""),
    ]
    assert ev.score(packs, ["lays", "", "", "rin"]) == {
        "packs": 4,
        "latin_name_visible": 2,
        "latin_named_right": 1,
        "bangla_name_visible": 1,
        "bangla_named_right": 0,
        "named": 2,
        "named_wrong": 1,
    }


def test_every_brand_in_the_answers_is_in_the_lexicon() -> None:
    packs = ev.read_packs(EVAL / "ocr_packs.csv")
    brands = {pack.brand for pack in packs if pack.brand}
    assert len(packs) == 270
    assert brands <= set(ev.read_lexicon(EVAL / "ocr_lexicon.csv"))
    assert all(bool(pack.brand) == bool(pack.script) for pack in packs)
