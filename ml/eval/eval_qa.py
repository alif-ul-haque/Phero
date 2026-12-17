"""Experiment E6: how well the EPR assistant answers the golden questions (AG-08, AI-08).

Run it from `backend/` with the backend's Python, after loading the clauses:

    python ../ml/eval/eval_qa.py                   # the model from LLM_PROVIDER
    python ../ml/eval/eval_qa.py --provider cache  # without a model: what people get offline
    python ../ml/eval/eval_qa.py --name gemini     # name of the result file

The questions have two parts. The assistant was improved with the `dev` questions, so only the
score on the `test` questions says how good it is on questions it has not seen.

The company figures are fixed below, so every run is comparable. Only the clause search reads the
database. Results go to `ml/reports/E6/<name>.json`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import sys
import time
import unicodedata
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, cast
from uuid import UUID

from phero.application.ports.assistant import (
    AssistantAnswer,
    AssistantQuestion,
    LlmPrompt,
    LlmResult,
)
from phero.application.ports.brand_queries import (
    BrandQueryRepository,
    CategoryCollectedRow,
    MonthlyTrendRow,
    ObligationRow,
)
from phero.config import Settings
from phero.domain.services.answer_guards import check_draft, find_numbers
from phero.domain.values import EprCategory
from phero.infrastructure.ai.agent.epr import EprNodes, LangGraphEprAssistant
from phero.infrastructure.ai.models import LazyEmbedder, open_llm
from phero.infrastructure.ai.tools.clauses import HybridClauseRetriever
from phero.infrastructure.ai.tools.epr_facts import EprFacts
from phero.infrastructure.db.repositories.clauses import SqlAlchemyClauseIndex
from phero.infrastructure.db.session import create_engine, create_session_factory

ML = Path(__file__).resolve().parents[1]
COMPANY = UUID("00000000-0000-0000-0000-0000000000e6")
NOW = datetime(2026, 12, 17, 6, 0, tzinfo=UTC)


class FixedFigures:
    """A made-up company: half of the flexible target, a little more than the rigid target."""

    async def get_company_name(self, company_id: UUID) -> str | None:
        return "Example company" if company_id == COMPANY else None

    async def list_obligations(self, company_id: UUID, epr_year: int) -> list[ObligationRow]:
        collect, recycle = (
            (Decimal("15"), Decimal("7.5")) if epr_year < 3 else (Decimal("30"), Decimal("15"))
        )
        return [
            ObligationRow(EprCategory.FLEXIBLE, Decimal("10000"), collect, recycle),
            ObligationRow(EprCategory.RIGID, Decimal("4000"), collect, recycle),
        ]

    async def list_collected_by_category(self, company_id: UUID) -> list[CategoryCollectedRow]:
        return [
            CategoryCollectedRow(EprCategory.FLEXIBLE, Decimal("750")),
            CategoryCollectedRow(EprCategory.RIGID, Decimal("610.5")),
        ]

    async def get_unattributed_kg(self) -> Decimal:
        return Decimal("88.4")

    async def list_thana_breakdown(self, company_id: UUID) -> list[object]:
        return []

    async def list_monthly_trend(
        self, company_id: UUID, *, months: int, now_utc: datetime
    ) -> list[MonthlyTrendRow]:
        return [
            MonthlyTrendRow("2026-10", Decimal("380"), 52),
            MonthlyTrendRow("2026-11", Decimal("420.25"), 61),
            MonthlyTrendRow("2026-12", Decimal("560.25"), 77),
        ]


class NoStore:
    """Every answer is asked fresh, so the times are real."""

    async def get(self, key: str) -> LlmResult | None:
        return None

    async def put(self, key: str, result: LlmResult) -> None:
        return None


class CountingLlm:
    """Counts the calls to the language model."""

    def __init__(self, llm: Any) -> None:
        self._llm = llm
        self.calls = 0

    async def generate(self, prompt: LlmPrompt) -> LlmResult:
        self.calls += 1
        return cast(LlmResult, await self._llm.generate(prompt))


def score(item: dict[str, Any], answer: AssistantAnswer) -> dict[str, bool]:
    """What is right about one answer. Numbers are compared in Bangla and English digits.

    `match` holds patterns for the meaning, such as a "not" in the answer to a yes-or-no question.
    It is a rough test: read the answers as well before quoting a score.
    """
    refs = [clause.ref for clause in answer.citations]
    said = {number.value for number in find_numbers(answer.text)}
    guard = check_draft(
        answer.text,
        facts=answer.facts,
        clauses={c.ref: f"{c.heading}. {c.text}" for c in answer.citations},
        citation_needed=False,
        lang=item["lang"],
    )
    result = {
        "refused_correctly": answer.refused == (item["kind"] == "refuse"),
        "numbers_found": all(Decimal(number) in said for number in item["say"]),
        "meaning": all(
            re.search(_nfc(pattern), _nfc(answer.text), re.IGNORECASE) for pattern in item["match"]
        ),
        "numbers_faithful": guard.numbers_ok,
        "right_clause": not item["refs"] or bool(set(refs) & set(item["refs"])),
        "right_language": not guard.wrong_language,
    }
    return {**result, "correct": all(result.values())}


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The numbers for the paper."""

    def share(values: list[bool]) -> float | None:
        return round(sum(values) / len(values), 3) if values else None

    scores = [row["score"] for row in rows]
    asked = [row for row in rows if row["kind"] != "refuse"]
    rule = [row for row in rows if row["refs"]]
    cited = [ref in row["refs"] for row in rule for ref in row["cited"]]
    seconds = sorted(row["seconds"] for row in rows)
    return {
        "questions": len(rows),
        "correct": share([s["correct"] for s in scores]),
        "numbers_faithful": share([s["numbers_faithful"] for s in scores]),
        "right_clause_cited": share([row["score"]["right_clause"] for row in rule]),
        "citation_precision": share(cited),
        "refusals_correct": share([s["refused_correctly"] for s in scores]),
        "first_draft_passed": share([r["attempts"] == 1 and not r["fallback"] for r in asked]),
        "answered_without_model": share([row["fallback"] for row in asked]),
        "seconds_median": round(statistics.median(seconds), 2),
        "seconds_p95": round(seconds[max(0, round(0.95 * len(seconds)) - 1)], 2),
    }


async def run(settings: Settings, golden: list[dict[str, Any]]) -> list[dict[str, Any]]:
    engine = create_engine(settings.database_url)
    sessions = create_session_factory(engine)
    llm = CountingLlm(open_llm(settings, NoStore()))
    nodes = EprNodes(
        llm=llm,
        retriever=HybridClauseRetriever(SqlAlchemyClauseIndex(sessions), LazyEmbedder(settings)),
        facts=EprFacts(
            cast(BrandQueryRepository, FixedFigures()),
            epr_year_start=date(2026, 8, 13),
            clock=lambda: NOW,
        ),
        writes=settings.llm_writes,
    )
    assistant = LangGraphEprAssistant(nodes, budget_s=settings.qa_budget_s)
    rows = []
    try:
        for item in golden:
            calls, start = llm.calls, time.perf_counter()
            answer = await assistant.answer(
                AssistantQuestion(item["question"], item["lang"], COMPANY)
            )
            row = {
                **item,
                "answer": answer.text,
                "cited": [clause.ref for clause in answer.citations],
                "tools": list(answer.tools),
                "attempts": answer.attempts,
                "fallback": answer.fallback,
                "model": answer.model,
                "model_calls": llm.calls - calls,
                "seconds": round(time.perf_counter() - start, 2),
                "score": score(item, answer),
            }
            rows.append(row)
            wrong = [name for name, good in row["score"].items() if not good]
            print(
                f"{item['id']:16} {row['seconds']:6.1f} s  {wrong or 'ok'}",
                flush=True,
            )
    finally:
        await engine.dispose()
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the EPR assistant on the golden questions")
    parser.add_argument("--provider", choices=["gemini", "ollama", "cache"])
    parser.add_argument("--split", choices=["dev", "test"], help="only these questions")
    parser.add_argument("--name", help="name of the result file, by default the provider")
    parser.add_argument("--budget", type=float, help="seconds per question before it gives up")
    args = parser.parse_args()

    settings = Settings()
    if args.provider:
        settings.llm_provider = args.provider
    if args.budget:
        settings.qa_budget_s = settings.llm_timeout_s = args.budget

    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    lines = (ML / "eval" / "epr_golden.jsonl").read_text(encoding="utf-8").splitlines()
    golden = [json.loads(line) for line in lines]
    golden = [item for item in golden if args.split in (None, item["split"])]
    rows = asyncio.run(run(settings, golden))
    result = {
        "experiment": "E6",
        "provider": settings.llm_provider,
        "model": {"gemini": settings.llm_model, "ollama": settings.ollama_model}.get(
            settings.llm_provider, "none"
        ),
        "budget_s": settings.qa_budget_s,
        "summary": {
            split: summary([row for row in rows if row["split"] == split])
            for split in dict.fromkeys(row["split"] for row in rows)
        },
        "answers": rows,
    }
    target = ML / "reports" / "E6" / f"{args.name or settings.llm_provider}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))
    print(f"saved in {target}")


if __name__ == "__main__":
    main()
