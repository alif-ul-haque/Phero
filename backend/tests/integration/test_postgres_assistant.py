"""Clause search, stored LLM answers and the question log on a real PostgreSQL (AG-05, AG-06)."""

from __future__ import annotations

import math
import os
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from phero.application.ports.assistant import (
    AssistantAnswer,
    Clause,
    LlmResult,
    QaLogRecord,
)
from phero.config import Settings
from phero.domain.services.answer_guards import Fact
from phero.infrastructure.ai.load_clauses import load_clauses, read_clauses
from phero.infrastructure.ai.models import open_embedder
from phero.infrastructure.ai.tools.clauses import HybridClauseRetriever
from phero.infrastructure.db.orm import (
    AgentRunOrm,
    AgentStepOrm,
    EprChunkOrm,
    EprDocumentOrm,
    QaLogOrm,
    UserOrm,
)
from phero.infrastructure.db.repositories.assistant import (
    SqlAlchemyLlmCache,
    SqlAlchemyQaLogRepository,
)
from phero.infrastructure.db.repositories.clauses import SqlAlchemyClauseIndex
from tests.fakes.assistant import CLAUSES_FILE
from tests.integration.server import Sessions

pytestmark = pytest.mark.skipif(
    not os.environ.get("PHERO_TEST_DATABASE_URL"),
    reason="PHERO_TEST_DATABASE_URL is not set",
)

# Ten questions of AG-05 and the clause that must be among the first three.
QUESTIONS = (
    ("en", "Do city corporation collections count for us?", "EPR-10(1)"),
    ("en", "How long do we have to register after we are listed?", "EPR-5(1)"),
    ("en", "What happens if we send false data?", "EPR-14(3)"),
    ("en", "Can we sell what we collect above our target?", "EPR-10(2)"),
    ("en", "When is the annual report due?", "EPR-13(2)"),
    ("bn", "সিটি কর্পোরেশনের সংগ্রহ কি গণনা হয়?", "EPR-10(1)"),
    ("bn", "প্লাস্টিকের শ্রেণি কয়টি?", "EPR-3"),
    ("bn", "শ্যাম্পুর মিনিপ্যাক কোন শ্রেণিতে পড়ে?", "EPR-3"),
    ("bn", "তৃতীয় বছরে লক্ষ্যমাত্রা কত?", "EPR-10(1)"),
    ("bn", "আমরা শুধু রপ্তানি করি, আমাদের কি মানতে হবে?", "EPR-1(2)"),
)


def one_hot(position: int) -> list[float]:
    return [1.0 if n == position else 0.0 for n in range(384)]


async def test_clauses_are_replaced_and_found_by_meaning(sessions: Sessions) -> None:
    index = SqlAlchemyClauseIndex(sessions)
    old = [Clause("EPR-98", "en", "Old", "Old text", "https://a")]
    await index.replace_all(title="t", sha256="1", clauses=old, embeddings=[one_hot(0)])
    new = [
        Clause("EPR-01", "en", "One", "First rule", "https://a"),
        Clause("EPR-02", "en", "Two", "Second rule", "https://b"),
        Clause("EPR-01", "bn", "এক", "প্রথম নিয়ম", "https://a"),
    ]
    await index.replace_all(
        title="t", sha256="2", clauses=new, embeddings=[one_hot(1), one_hot(2), one_hot(1)]
    )

    middle = [0.0, 0.8, 0.6, *([0.0] * 381)]
    found = await index.nearest(middle, lang="en", limit=5)
    assert [(hit.clause.ref, hit.clause.source) for hit in found] == [
        ("EPR-01", "https://a"),
        ("EPR-02", "https://b"),
    ]
    assert found[0].distance is not None and math.isclose(found[0].distance, 0.2, abs_tol=1e-6)
    async with sessions() as session:
        assert await session.scalar(select(func.count()).select_from(EprChunkOrm)) == 3
        assert await session.scalar(select(func.count()).select_from(EprDocumentOrm)) == 3


async def test_word_search_finds_bangla_and_ignores_search_syntax(sessions: Sessions) -> None:
    index = SqlAlchemyClauseIndex(sessions)
    await load_clauses(CLAUSES_FILE, index=index, embedder=None)
    search = HybridClauseRetriever(index, None)

    found = await search.search("Pyrolysis কি গণ্য হয়?", lang="bn", k=3)
    assert found[0].ref == "EPR-2(ক)(16)"
    assert all(clause.lang == "bn" for clause in found)
    assert (await search.search("pyrolysis'); DROP x; -- & | ! <->", lang="en", k=1))[
        0
    ].ref == "EPR-2(ক)(16)"
    assert await search.search("???", lang="en", k=3) == []


async def test_the_expected_clause_is_in_the_first_three(sessions: Sessions) -> None:
    settings = Settings(models_dir=str(Path(__file__).resolve().parents[3] / "ml" / "models"))
    embedder = open_embedder(settings)
    if embedder is None:
        pytest.skip("The embedding model is not downloaded")
    index = SqlAlchemyClauseIndex(sessions)
    await load_clauses(CLAUSES_FILE, index=index, embedder=embedder)
    search = HybridClauseRetriever(index, embedder)
    missed = []
    for lang, question, ref in QUESTIONS:
        found = [c.ref for c in await search.search(question, lang=lang, k=3)]  # type: ignore[arg-type]
        if ref not in found:
            missed.append((question, ref, found))
    assert missed == []


async def test_stored_answers_can_be_written_twice(sessions: Sessions) -> None:
    cache, key = SqlAlchemyLlmCache(sessions), uuid4().hex
    assert await cache.get(key) is None
    await cache.put(key, LlmResult("one", "m"))
    await cache.put(key, LlmResult("two", "m"))
    assert await cache.get(key) == LlmResult("two", "m")


async def test_a_question_is_logged_with_its_facts(sessions: Sessions) -> None:
    async with sessions() as session:
        user = (
            await session.execute(select(UserOrm).where(UserOrm.company_id.is_not(None)).limit(1))
        ).scalar_one()
    assert user.company_id is not None
    clause = read_clauses(CLAUSES_FILE)[0]
    question = f"q-{uuid4()}"
    answer = AssistantAnswer(
        text="a",
        citations=(clause,),
        facts=(Fact("epr_year", "1", "count"),),
        numbers_ok=True,
        citations_ok=True,
        attempts=3,
        fallback=True,
        refused=False,
        model="none",
    )
    await SqlAlchemyQaLogRepository(sessions).add(
        QaLogRecord(user.company_id, user.id, question, answer, latency_ms=12)
    )
    async with sessions() as session:
        row = (
            await session.execute(select(QaLogOrm).where(QaLogOrm.question == question))
        ).scalar_one()
    assert row.citations == [{"ref": clause.ref, "heading": clause.heading}]
    assert row.facts == [{"name": "epr_year", "value": "1", "unit": "count"}]
    assert (row.guard_passed, row.attempts, row.latency_ms) == (False, 3, 12)


async def test_runs_of_the_assistant_are_recorded(sessions: Sessions) -> None:
    from phero.application.ports.assistant import AssistantQuestion
    from phero.infrastructure.ai.agent.epr import EprNodes, LangGraphEprAssistant
    from phero.infrastructure.db.repositories.telemetry import SqlAlchemyAgentTelemetryRepository
    from tests.agents.test_epr_assistant import OURS, facts_tool
    from tests.fakes.assistant import FakeClauseIndex, ScriptedLlm

    async with sessions() as session:
        before = set((await session.scalars(select(AgentRunOrm.id))).all())
    nodes = EprNodes(
        llm=ScriptedLlm(),
        retriever=HybridClauseRetriever(FakeClauseIndex(), None),
        facts=facts_tool(),
    )
    assistant = LangGraphEprAssistant(
        nodes, budget_s=5, recorder=SqlAlchemyAgentTelemetryRepository(sessions)
    )
    await assistant.answer(AssistantQuestion("Do city collections count?", "en", OURS))
    async with sessions() as session:
        run = (
            await session.execute(select(AgentRunOrm).where(AgentRunOrm.id.not_in(before)))
        ).scalar_one()
        steps = await session.scalars(
            select(AgentStepOrm).where(AgentStepOrm.run_id == run.id).order_by(AgentStepOrm.id)
        )
        assert [step.node for step in steps] == ["plan", "run_tools", "draft", "fallback"]
    assert (run.graph, run.status, run.outcome) == ("epr_assistant", "finished", "fallback")
