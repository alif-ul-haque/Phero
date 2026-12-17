"""Finds the guideline clauses for a question, by meaning and by words (AG-05)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

import structlog

from phero.application.ports.assistant import (
    Clause,
    ClauseIndex,
    Lang,
    TextEmbedder,
)

_logger = structlog.get_logger(__name__)

# Words that are in almost every question and say nothing about its subject.
_COMMON_WORDS = """
a about an and any are as at be by can company do does for from has have how i if in is it its many
may me much must my need not of on one or our plastic should tell that the their them there they
this to us was we what when which who why will with would you your
আমরা আমাদের আমার আমি আর এই এক একটি ও কত কবে কি কী কীভাবে কে কোন কোনো কোম্পানি জন্য তা থেকে দিতে না
প্লাস্টিক প্লাস্টিকের বা মধ্যে যদি হবে হয়
"""
_STOP_WORDS = frozenset(unicodedata.normalize("NFC", _COMMON_WORDS).split())
_WORD = re.compile(r"[^\s,.;:!?()\[\]{}।\"'*_/|&<>%–—-]+")
_MAX_WORDS = 24
# Reciprocal rank fusion. A smaller number gives more weight to the first places.
_FUSION = 10


def search_words(question: str) -> list[str]:
    """Words worth searching for, each once."""
    text = unicodedata.normalize("NFC", question)
    words = (word.casefold() for word in _WORD.findall(text))
    return list(dict.fromkeys(w for w in words if len(w) > 1 and w not in _STOP_WORDS))[:_MAX_WORDS]


class HybridClauseRetriever:
    """Combines both searches. Without the embedding model it searches by words only."""

    def __init__(self, index: ClauseIndex, embedder: TextEmbedder | None) -> None:
        self._index = index
        self._embedder = embedder

    async def search(self, query: str, *, lang: Lang, k: int) -> list[Clause]:
        pool = max(k * 2, 10)
        by_words = await self._index.by_words(search_words(query), lang=lang, limit=pool)
        rankings = [by_words, *await self._by_meaning(query, lang=lang, limit=pool)]

        scores: dict[str, float] = {}
        for ranking in rankings:
            for place, clause in enumerate(ranking, 1):
                scores[clause.ref] = scores.get(clause.ref, 0.0) + 1 / (_FUSION + place)
        best = sorted(scores, key=lambda ref: (-scores[ref], ref))[:k]
        clauses = {c.ref: c for ranking in rankings for c in ranking if c.lang == lang}
        if missing := [ref for ref in best if ref not in clauses]:
            clauses.update({c.ref: c for c in await self._index.by_refs(missing, lang=lang)})
        return [clauses[ref] for ref in best if ref in clauses]

    async def translations(self, refs: Sequence[str]) -> dict[str, str]:
        return {c.ref: c.text for c in await self._index.by_refs(refs, lang="en")}

    async def _by_meaning(self, query: str, *, lang: Lang, limit: int) -> list[list[Clause]]:
        """Closest clauses in both languages. Meaning so counts twice as much as shared words."""
        if self._embedder is None:
            return []
        try:
            embedding = await self._embedder.embed_query(query)
        except Exception as exc:
            _logger.warning("clause_embedding_failed", error=type(exc).__name__)
            return []
        languages: tuple[Lang, Lang] = (lang, "en" if lang == "bn" else "bn")
        return [
            [found.clause for found in await self._index.nearest(embedding, lang=one, limit=limit)]
            for one in languages
        ]
