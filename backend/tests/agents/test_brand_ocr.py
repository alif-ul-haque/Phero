"""Brand names are read from packs, and any doubt ends as "unknown" (ML-05, FR-BRD-02, AI-10)."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import cv2
import numpy as np
import pytest

from phero.application.ports.ml import Box, Detection, ImageRef
from phero.config import Settings
from phero.domain.model.verification import BrandSource, DetectorClass
from phero.infrastructure.ai.models import open_brand_recognizer
from phero.infrastructure.ai.models.not_ready import BrandRecognizerNotReady, NotReadyError
from phero.infrastructure.ai.models.ocr import (
    TextLine,
    TextReader,
    decode,
    find_boxes,
    open_reader,
    straighten,
)
from phero.infrastructure.ai.tools.brand_names import (
    Spelling,
    find_brand,
    read_lexicon,
    spellings,
    words_of,
)
from phero.infrastructure.ai.tools.brands import UNKNOWN, OcrBrandRecognizer, OcrLimits
from tests.fakes.storage import FakeObjectStorage

SUN, KURKURE, KURMURE, LAYS = (uuid4() for _ in range(4))
KNOWN = [
    *spellings(SUN, ["Sun", "Sun Chips"]),
    *spellings(KURKURE, ["Kurkure", "কুড়কুড়ে"]),
    *spellings(LAYS, ["Lay's", "Lay's Classic"]),
]
PHOTO = ImageRef("mat.png", "0" * 64)
LIMITS = OcrLimits(match_min=0.9, conf_min=0.7, budget_s=3)


def brand_in(*texts: str, conf: float = 0.95, known: Sequence[Spelling] = KNOWN) -> UUID | None:
    lines = [TextLine(text, conf) for text in texts]
    found = find_brand(lines, known, match_min=0.9, conf_min=0.7)
    return found[0] if found else None


# ---------------------------------------------------------------------- names


def test_words_have_no_signs_and_small_letters() -> None:
    assert words_of("LAY'S  Classic-Salted") == ("lays", "classic", "salted")
    assert words_of("লেই'স চিপস") == ("লেইস", "চিপস")
    assert words_of("!!") == ()


def test_a_short_name_alone_proves_nothing() -> None:
    # A dirty ZISUN pack shows only "SUN".
    assert brand_in("SUN") is None
    assert brand_in("Lay's") is None
    assert brand_in("SUN", "party laban") is None


def test_a_short_name_counts_with_its_second_word_even_on_another_line() -> None:
    assert brand_in("Sun", "Masala", "Chips") == SUN
    assert brand_in("Classic Salted", "Lay's") == LAYS


def test_two_real_brands_with_one_letter_difference_are_not_mixed_up() -> None:
    assert brand_in("Kurkure") == KURKURE
    assert brand_in("Kurmure") is None
    both = [*KNOWN, *spellings(KURMURE, ["Kurmure"])]
    assert brand_in("KURMURE", known=both) == KURMURE


def test_a_long_name_may_have_one_wrong_letter() -> None:
    known = spellings(LAYS, ["Bashundhara"])
    assert brand_in("Bashundhora", known=known) == LAYS


def test_two_brands_on_one_pack_or_unsure_letters_mean_unknown() -> None:
    assert brand_in("Kurkure", "Sun Chips") is None
    assert brand_in("Kurkure", conf=0.6) is None
    assert brand_in() is None


def test_the_confidence_is_that_of_the_weakest_word() -> None:
    lines = [TextLine("Sun", 0.99), TextLine("Chips", 0.8)]
    assert find_brand(lines, KNOWN, match_min=0.9, conf_min=0.7) == (SUN, 0.8)


def test_the_lexicon_file_is_read_with_all_spellings(tmp_path: Path) -> None:
    file = tmp_path / "lexicon.csv"
    file.write_text(
        "brand_key,name_en,name_bn,other_spellings\nlays,Lay's,লেই'স,Lay's Classic| \n",
        encoding="utf-8-sig",  # Excel writes this.
    )
    assert read_lexicon(file) == {"lays": ["Lay's", "লেই'স", "Lay's Classic"]}
    assert read_lexicon(tmp_path / "missing.csv") == {}


def test_the_lexicon_of_the_app_can_be_read() -> None:
    names = read_lexicon(Path(__file__).resolve().parents[3] / "data" / "brands" / "lexicon.csv")
    assert all(key and spelled for key, spelled in names.items())


# -------------------------------------------------------------------- reading


def test_text_boxes_grow_and_the_highest_comes_first() -> None:
    text_map = np.zeros((200, 300), np.float32)
    text_map[20:30, 20:120] = 0.9
    text_map[100:130, 50:250] = 0.9
    text_map[180:190, 10:100] = 0.4  # too weak
    big, small = find_boxes(text_map)
    assert big[:, 1].min() < 100 and big[:, 1].max() > 130
    assert small[:, 0].min() < 20 and small[:, 0].max() > 120
    assert find_boxes(np.zeros((64, 64), np.float32)) == []


def test_a_turned_line_is_laid_flat() -> None:
    photo = np.zeros((300, 300, 3), np.uint8)
    photo[50:250, 100:140] = 255  # a line that stands upright
    box = np.float32([[100, 50], [140, 50], [140, 250], [100, 250]])
    flat = straighten(photo, cast(Any, box))
    assert flat.shape == (48, 240, 3)
    assert flat[:, 5:-5].mean() > 240


def test_letters_are_put_together() -> None:
    letters = ("", "a", "b", " ")
    scores = np.full((7, 4), 0.0)
    for column, number in enumerate((1, 1, 0, 1, 3, 2, 0)):
        scores[column, number] = 0.9
    assert decode(scores, letters) == TextLine("aa b", pytest.approx(0.9))  # type: ignore[arg-type]
    assert decode(np.eye(4)[[0, 0]], letters) == TextLine("", 0.0)


# --------------------------------------------------------------- whole photos


class Names:
    def __init__(self, known: list[Spelling]) -> None:
        self._known = known

    async def load(self) -> list[Spelling]:
        return self._known


class ScriptedReader:
    """Says the next text for every pack, and keeps the packs."""

    version = "ocr-test"

    def __init__(self, *texts: str) -> None:
        self._texts = list(texts)
        self.packs: list[Any] = []

    def lines(self, pack: Any) -> tuple[TextLine, ...]:
        self.packs.append(pack)
        return (TextLine(self._texts[len(self.packs) - 1], 0.95),)


def item(x1: float, y1: float, x2: float, y2: float) -> Detection:
    return Detection(DetectorClass.SACHET_PACKET, 0.9, Box(x1, y1, x2, y2))


async def stored_photo(side: int = 1000) -> FakeObjectStorage:
    ok, data = cv2.imencode(".png", np.zeros((side, side, 3), np.uint8))
    assert ok
    storage = FakeObjectStorage()
    await storage.put(PHOTO.storage_key, data.tobytes(), content_type="image/png")
    return storage


def recognizer(
    storage: FakeObjectStorage, reader: ScriptedReader, known: list[Spelling], **options: Any
) -> OcrBrandRecognizer:
    return OcrBrandRecognizer(
        storage, cast(TextReader, reader), Names(known), limits=LIMITS, **options
    )


async def test_every_item_gets_its_own_answer_and_the_largest_is_read_first() -> None:
    reader = ScriptedReader("Kurkure", "who knows")
    items = [item(0, 0, 0.2, 0.2), item(0.5, 0.5, 1, 1), item(0.3, 0.3, 0.32, 0.32)]
    result = await recognizer(await stored_photo(), reader, KNOWN).recognize(PHOTO, items)

    assert result.model_version == "ocr-test"
    assert result.predictions[0] == UNKNOWN
    assert result.predictions[1].brand_id == KURKURE
    assert result.predictions[1].source is BrandSource.OCR
    assert result.predictions[2] == UNKNOWN  # 20 pixels: not even read
    assert [pack.shape[:2] for pack in reader.packs] == [(500, 500), (200, 200)]


async def test_when_the_time_is_over_the_rest_stays_unknown() -> None:
    times = iter([0.0, 0.0, 2.9, 3.1])
    reader = ScriptedReader("Kurkure", "Kurkure", "Kurkure")
    items = [item(0, 0, 0.3, 0.3), item(0.3, 0.3, 0.6, 0.6), item(0.6, 0.6, 0.9, 0.9)]
    ocr = recognizer(await stored_photo(), reader, KNOWN, clock=lambda: next(times))
    result = await ocr.recognize(PHOTO, items)
    assert len(reader.packs) == 2
    assert sum(prediction == UNKNOWN for prediction in result.predictions) == 1


async def test_without_known_brands_or_items_nothing_is_read() -> None:
    reader = ScriptedReader()
    storage = FakeObjectStorage()  # The photo is not even loaded.
    result = await recognizer(storage, reader, []).recognize(PHOTO, [item(0, 0, 1, 1)])
    assert result.predictions == (UNKNOWN,)
    assert (await recognizer(storage, reader, KNOWN).recognize(PHOTO, [])).predictions == ()


async def test_without_model_files_no_brand_is_named(tmp_path: Path) -> None:
    settings = Settings(models_dir=str(tmp_path))
    for content in (None, b"broken"):
        if content:
            (tmp_path / "brand-ocr").mkdir()
            for name in ("det.onnx", "rec.onnx"):
                (tmp_path / "brand-ocr" / name).write_bytes(content)
        ocr = open_brand_recognizer(settings, FakeObjectStorage(), cast(Any, None))
        assert isinstance(ocr, BrandRecognizerNotReady)
        with pytest.raises(NotReadyError):
            await ocr.recognize(PHOTO, [])


def test_the_installed_models_read_text_in_every_direction() -> None:
    """Needs the real files: `MODELS_DIR`, or ml/models in this repository."""
    models = os.environ.get("MODELS_DIR") or Path(__file__).resolve().parents[3] / "ml" / "models"
    folder = Path(models) / "brand-ocr"
    if not (folder / "rec.onnx").is_file():
        pytest.skip("The text models are not downloaded")
    photo = np.full((400, 600, 3), 60, np.uint8)
    cv2.putText(photo, "KURKURE", (60, 220), cv2.FONT_HERSHEY_DUPLEX, 3.5, (255, 255, 255), 8)
    reader = open_reader(folder, threads=2)
    for turns in range(4):
        lines = reader.lines(np.ascontiguousarray(np.rot90(photo, turns)))
        assert find_brand(lines, KNOWN, match_min=0.9, conf_min=0.7) is not None, turns
