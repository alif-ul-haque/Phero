"""Finds a brand name in the text that was read from a pack (ML-05, FR-BRD-02).

A wrong brand is worse than no brand, because a company pays for the weight (AI-10). So the rules
are strict, and any doubt ends as "unknown":

- A short name never counts alone. On a dirty ZISUN pack the visible letters were "SUN".
  It needs a second word, such as "Sun Chips".
- Short words must be read exactly. Long ones may have a small mistake, but "Kurmure" is not
  "Kurkure": both are real brands.
- Two different brands on one pack: unknown.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import structlog
from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.infrastructure.db.orm import BrandOrm

if TYPE_CHECKING:  # The model library loads only when the model is there.
    from phero.infrastructure.ai.models.ocr import TextLine

_logger = structlog.get_logger(__name__)

_MIN_LETTERS = 5
_APOSTROPHES = re.compile(r"['’‘`]")
_NO_WORD = re.compile(r"[^\w\u0980-\u09ff]+")


@dataclass(frozen=True, slots=True)
class Spelling:
    """One way in which a brand name appears on packs, as separate words."""

    brand_id: UUID
    words: tuple[str, ...]


def words_of(text: str) -> tuple[str, ...]:
    """Small letters, without signs: "Lay's" becomes "lays"."""
    text = unicodedata.normalize("NFC", text).casefold()
    return tuple(_NO_WORD.sub(" ", _APOSTROPHES.sub("", text)).split())


def spellings(brand_id: UUID, names: Iterable[str]) -> list[Spelling]:
    """The spellings that are long enough to prove a brand."""
    found = {words_of(name) for name in names}
    return [
        Spelling(brand_id, words)
        for words in sorted(found)
        if sum(len(word) for word in words) >= _MIN_LETTERS
    ]


def find_brand(
    lines: Sequence[TextLine], known: Sequence[Spelling], *, match_min: float, conf_min: float
) -> tuple[UUID, float] | None:
    """The one brand whose name is on the pack and how sure that is, or None."""
    read = [
        (word, line.conf) for line in lines if line.conf >= conf_min for word in words_of(line.text)
    ]
    found: dict[UUID, float] = {}
    for spelling in known:
        sure = min(
            (max((_same(word, seen, match_min) * conf for seen, conf in read), default=0.0))
            for word in spelling.words
        )
        if sure > 0:
            found[spelling.brand_id] = max(sure, found.get(spelling.brand_id, 0.0))
    if len(found) != 1:
        return None
    ((brand_id, sure),) = found.items()
    return brand_id, round(sure, 4)


def _same(word: str, seen: str, match_min: float) -> float:
    """How alike two words are, from 0 to 1. Below the limit it is 0."""
    if len(word) < _MIN_LETTERS:
        return float(word == seen)
    alike = fuzz.ratio(word, seen) / 100
    return alike if alike >= match_min else 0.0


def read_lexicon(file: Path) -> dict[str, list[str]]:
    """Names per brand key from `data/brands/lexicon.csv`. Without the file there are none."""
    if not file.is_file():
        _logger.warning("brand_lexicon_missing", file=str(file))
        return {}
    names: dict[str, list[str]] = {}
    with file.open(encoding="utf-8-sig", newline="") as rows:
        for row in csv.DictReader(rows):
            cells = [row.get("name_en"), row.get("name_bn")]
            cells += (row.get("other_spellings") or "").split("|")
            key = (row.get("brand_key") or "").strip()
            names.setdefault(key, []).extend(c.strip() for c in cells if c and c.strip())
    return names


class SqlBrandNames:
    """The brands in the database, with the extra spellings from the lexicon."""

    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], lexicon: Mapping[str, list[str]]
    ) -> None:
        self._session_factory = session_factory
        self._lexicon = lexicon

    async def load(self) -> list[Spelling]:
        """Read for every drop-off, so a new brand counts at once."""
        async with self._session_factory() as session:
            brands = (
                await session.execute(
                    select(BrandOrm.id, BrandOrm.key, BrandOrm.name_en, BrandOrm.name_bn)
                )
            ).all()
        return [
            spelling
            for brand in brands
            for spelling in spellings(
                brand.id, [brand.name_en, brand.name_bn, *self._lexicon.get(brand.key, [])]
            )
        ]


class SqlBrandIds:
    """The brands in the database by key, for the brand model."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def load(self) -> dict[str, UUID]:
        """Read for every drop-off, so a new brand counts at once."""
        async with self._session_factory() as session:
            brands = (await session.execute(select(BrandOrm.key, BrandOrm.id))).all()
        return {brand.key: brand.id for brand in brands}
