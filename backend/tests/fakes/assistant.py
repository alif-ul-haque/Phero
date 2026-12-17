"""Fakes for the EPR assistant: a scripted language model, an index in memory and a log."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from phero.application.ports.assistant import (
    AssistantAnswer,
    AssistantQuestion,
    Clause,
    FoundClause,
    Lang,
    LlmPrompt,
    LlmResult,
    LlmUnavailableError,
    QaLogRecord,
)
from phero.infrastructure.ai.load_clauses import read_clauses

CLAUSES_FILE = Path(__file__).resolve().parents[3] / "data" / "epr" / "clauses.jsonl"


class ScriptedLlm:
    """Gives the prepared answers in order and keeps the prompts. Without one, it is offline."""

    def __init__(self, *answers: str | dict[str, Any]) -> None:
        self._answers = [a if isinstance(a, str) else json.dumps(a) for a in answers]
        self.prompts: list[LlmPrompt] = []

    async def generate(self, prompt: LlmPrompt) -> LlmResult:
        self.prompts.append(prompt)
        if not self._answers:
            raise LlmUnavailableError
        return LlmResult(text=self._answers.pop(0), model="scripted")


class FakeClauseIndex:
    """The real clauses, searched by counting shared words."""

    def __init__(self, clauses: Sequence[Clause] | None = None) -> None:
        self.clauses = list(read_clauses(CLAUSES_FILE) if clauses is None else clauses)

    async def nearest(
        self, embedding: Sequence[float], *, lang: Lang, limit: int
    ) -> list[FoundClause]:
        return []

    async def by_words(self, words: Sequence[str], *, lang: Lang, limit: int) -> list[Clause]:
        def hits(clause: Clause) -> int:
            text = f"{clause.heading} {clause.text}".casefold()
            return sum(word in text for word in words)

        found = [c for c in self.clauses if c.lang == lang and hits(c)]
        return sorted(found, key=hits, reverse=True)[:limit]

    async def by_refs(self, refs: Sequence[str], *, lang: Lang) -> list[Clause]:
        return [c for c in self.clauses if c.lang == lang and c.ref in refs]

    async def replace_all(
        self,
        *,
        title: str,
        sha256: str,
        clauses: Sequence[Clause],
        embeddings: Sequence[Sequence[float]] | None,
    ) -> None:
        self.clauses = list(clauses)


class FakeAssistant:
    """Always gives the same answer and remembers the questions."""

    def __init__(self, answer: AssistantAnswer) -> None:
        self._answer = answer
        self.questions: list[AssistantQuestion] = []

    async def answer(self, question: AssistantQuestion) -> AssistantAnswer:
        self.questions.append(question)
        return self._answer


class FakeQaLog:
    """Keeps the log rows in a list."""

    def __init__(self, *, broken: bool = False) -> None:
        self.records: list[QaLogRecord] = []
        self._broken = broken

    async def add(self, record: QaLogRecord) -> None:
        if self._broken:
            raise ConnectionError("database is down")
        self.records.append(record)
