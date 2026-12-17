"""The clauses and the search in them (AG-05)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from phero.application.ports.assistant import Clause, FoundClause, Lang
from phero.domain.services.answer_guards import find_citations, find_numbers
from phero.infrastructure.ai.load_clauses import citation_ref, load_clauses, read_clauses
from phero.infrastructure.ai.tools.clauses import HybridClauseRetriever, search_words
from tests.fakes.assistant import CLAUSES_FILE, FakeClauseIndex


def test_there_are_enough_clauses_and_each_can_be_cited() -> None:
    clauses = read_clauses(CLAUSES_FILE)
    assert len({clause.ref for clause in clauses}) >= 20
    for clause in clauses:
        assert clause.source is not None and clause.source.startswith("https://")
        assert find_citations(f"[{clause.ref}]") == [clause.ref]


def test_both_languages_of_a_clause_give_the_same_targets() -> None:
    """A wrong digit in one language would be an answer with a wrong rule."""
    percent: dict[str, list[set[object]]] = {}
    for clause in read_clauses(CLAUSES_FILE):
        numbers: set[object] = {n.value for n in find_numbers(clause.text) if n.unit == "pct"}
        percent.setdefault(clause.ref, []).append(numbers)
    assert {ref for ref, (one, two) in percent.items() if one != two} == set()
    assert len(percent["EPR-10(1)"][0]) == 3


@pytest.mark.parametrize(
    "rows",
    [
        [("১", "en")],
        [("১", "en"), ("১", "en")],
        [("১", "en"), ("১", "bn"), ("১", "bn")],
        [("১", "en"), ("১", "fr")],
    ],
)
def test_a_file_with_missing_or_double_clauses_is_refused(
    rows: list[tuple[str, str]], tmp_path: Path
) -> None:
    file = tmp_path / "clauses.jsonl"
    lines = [json.dumps({"ref": r, "lang": lang, "heading": "h", "text": "t"}) for r, lang in rows]
    file.write_text("\n".join(lines), encoding="utf-8")
    with pytest.raises(ValueError, match="clauses.jsonl"):
        read_clauses(file)


def test_a_clause_is_cited_with_its_gazette_number() -> None:
    assert citation_ref("১০(১)") == "EPR-10(1)"
    assert citation_ref("২(ক)(১৬)") == "EPR-2(ক)(16)"
    assert citation_ref("পরিশিষ্ট-চ") == "EPR-চ"
    with pytest.raises(ValueError, match="numbered"):
        citation_ref("ten")


def test_a_translation_says_that_it_is_one() -> None:
    for clause in read_clauses(CLAUSES_FILE):
        assert clause.heading.endswith("(unofficial translation)") == (clause.lang == "en")


async def test_loading_works_without_the_embedding_model() -> None:
    index = FakeClauseIndex([])
    assert len(await load_clauses(CLAUSES_FILE, index=index, embedder=None)) == len(index.clauses)


def test_only_meaningful_words_are_searched() -> None:
    assert search_words("What is the target | for (sachets) & co?") == ["target", "sachets", "co"]
    assert search_words("What is it?") == []


def note(ref: str) -> Clause:
    return Clause(ref=ref, lang="en", heading=ref, text=ref)


class TwoRankings(FakeClauseIndex):
    async def nearest(self, embedding: object, *, lang: Lang, limit: int) -> list[FoundClause]:
        return [FoundClause(note(ref), 0.1) for ref in ("A", "B", "C")]

    async def by_words(self, words: object, *, lang: Lang, limit: int) -> list[Clause]:
        return [note(ref) for ref in ("B", "D")]


class Embedder:
    def __init__(self, *, broken: bool = False) -> None:
        self._broken = broken

    async def embed_query(self, text: str) -> list[float]:
        if self._broken:
            raise RuntimeError
        return [0.0]

    async def embed_passages(self, texts: object) -> list[list[float]]:
        raise NotImplementedError


async def test_a_clause_found_by_both_searches_comes_first() -> None:
    async def refs(embedder: Embedder | None, k: int = 4) -> list[str]:
        search = HybridClauseRetriever(TwoRankings([]), embedder)
        return [clause.ref for clause in await search.search("target", lang="en", k=k)]

    assert await refs(Embedder()) == ["B", "A", "C", "D"]
    assert await refs(Embedder(), k=2) == ["B", "A"]
    assert await refs(Embedder(broken=True)) == ["B", "D"]
    assert await refs(None) == ["B", "D"]
