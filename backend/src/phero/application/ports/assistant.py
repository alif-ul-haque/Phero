"""Ports of the EPR assistant: the LLM, the clause search and the question log (FR-QA)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol
from uuid import UUID

from phero.domain.services.answer_guards import Fact

type Lang = Literal["bn", "en"]


@dataclass(frozen=True, slots=True)
class Clause:
    """One clause of the EPR guideline that the assistant may cite."""

    ref: str
    lang: Lang
    heading: str
    text: str
    source: str | None = None


@dataclass(frozen=True, slots=True)
class FoundClause:
    """A clause with its distance to the question: 0 is the same meaning, None is not measured."""

    clause: Clause
    distance: float | None = None


class TextEmbedder(Protocol):
    """Turns text into vectors, so that texts with the same meaning are close together."""

    async def embed_query(self, text: str) -> list[float]: ...

    async def embed_passages(self, texts: Sequence[str]) -> list[list[float]]: ...


class ClauseIndex(Protocol):
    """Stores the clauses and searches them by meaning and by words."""

    async def nearest(
        self, embedding: Sequence[float], *, lang: Lang, limit: int
    ) -> list[FoundClause]: ...

    async def by_words(self, words: Sequence[str], *, lang: Lang, limit: int) -> list[Clause]: ...

    async def by_refs(self, refs: Sequence[str], *, lang: Lang) -> list[Clause]: ...

    async def replace_all(
        self,
        *,
        title: str,
        sha256: str,
        clauses: Sequence[Clause],
        embeddings: Sequence[Sequence[float]] | None,
    ) -> None: ...


class ClauseRetriever(Protocol):
    """Finds the clauses that belong to a question, best first."""

    async def search(self, query: str, *, lang: Lang, k: int) -> list[Clause]: ...

    async def translations(self, refs: Sequence[str]) -> dict[str, str]:
        """The English text of each clause."""
        ...


@dataclass(frozen=True, slots=True)
class LlmPrompt:
    """One request to a language model. `schema` asks for JSON of that shape."""

    system: str
    user: str
    schema: dict[str, Any] | None = None
    max_tokens: int = 2048


@dataclass(frozen=True, slots=True)
class LlmResult:
    """Text of the model and the model that wrote it."""

    text: str
    model: str


class LlmUnavailableError(Exception):
    """No language model could answer. The caller must have an answer of its own."""


class Llm(Protocol):
    """A language model. Raises `LlmUnavailableError` and nothing else."""

    async def generate(self, prompt: LlmPrompt) -> LlmResult: ...


class LlmCache(Protocol):
    """Earlier answers of a language model, for demos without internet."""

    async def get(self, key: str) -> LlmResult | None: ...

    async def put(self, key: str, result: LlmResult) -> None: ...


@dataclass(frozen=True, slots=True)
class AssistantQuestion:
    """A question with its tenant. The company comes from the login, never from the model."""

    text: str
    lang: Lang
    company_id: UUID


@dataclass(frozen=True, slots=True)
class AssistantAnswer:
    """The checked answer and everything that supports it."""

    text: str
    citations: tuple[Clause, ...]
    facts: tuple[Fact, ...]
    numbers_ok: bool
    citations_ok: bool
    attempts: int
    fallback: bool
    refused: bool
    model: str
    tools: tuple[str, ...] = field(default=())


class EprAssistant(Protocol):
    """Answers one question. It only reads; it never changes anything."""

    async def answer(self, question: AssistantQuestion) -> AssistantAnswer: ...


@dataclass(frozen=True, slots=True)
class QaLogRecord:
    """One answered question for the log (FR-QA-05)."""

    company_id: UUID
    user_id: UUID
    question: str
    answer: AssistantAnswer
    latency_ms: int


class QaLogRepository(Protocol):
    """Writes answered questions to `qa_logs`."""

    async def add(self, record: QaLogRecord) -> None: ...
