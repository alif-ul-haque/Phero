"""Steps of the EPR assistant (buildplan §4.4). One method per step."""

from __future__ import annotations

import asyncio
import json
import re
import time
from collections.abc import Callable, Collection, Mapping
from dataclasses import replace
from itertools import zip_longest
from typing import Any

import structlog

from phero.application.ports.assistant import (
    AssistantAnswer,
    Clause,
    ClauseRetriever,
    Lang,
    Llm,
    LlmPrompt,
    LlmResult,
    LlmUnavailableError,
)
from phero.domain.services.answer_guards import (
    Fact,
    GuardReport,
    check_draft,
    find_citations,
)
from phero.infrastructure.ai.agent.epr import texts
from phero.infrastructure.ai.agent.epr.plan import PLAN_SCHEMA, plan_by_rules, read_plan
from phero.infrastructure.ai.agent.epr.state import EprState
from phero.infrastructure.ai.prompts import load_prompt
from phero.infrastructure.ai.tools.epr_facts import EprFacts
from phero.infrastructure.ai.utils.telemetry import NodeOutput

PLAN_PROMPT = "plan.v1"
ANSWER_PROMPT = "answer.v1"
CHECK_PROMPT = "check.v1"
CHECK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "evidence": {"type": "string"},
        "law_says": {"type": "string"},
        "verdict": {"type": "string", "enum": ["same", "different"]},
    },
    "required": ["evidence", "law_says", "verdict"],
}
NO_ANSWER = "NO_ANSWER"
NO_MODEL = "none"
MAX_CLAUSES = 6
_MIN_TIME_LEFT_S = 1.0
_LANGUAGE = {"bn": "Bangla", "en": "English"}

_logger = structlog.get_logger(__name__)


class EprNodes:
    """Plan, look up, write, check. The company is taken from the question's login only."""

    def __init__(
        self,
        *,
        llm: Llm,
        retriever: ClauseRetriever,
        facts: EprFacts,
        writes: Collection[Lang] = ("bn", "en"),
        max_drafts: int = 3,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._llm = llm
        self._retriever = retriever
        self._facts = facts
        # Languages in which the model writes well enough. Others get the clauses as they are.
        self._writes = frozenset(writes)
        self.max_drafts = max_drafts
        self._now = now

    async def plan(self, state: EprState) -> NodeOutput:
        """Choose the topic and the tools."""
        question = state["question"]
        user = json.dumps({"question": question.text}, ensure_ascii=False)
        prompt = LlmPrompt(load_prompt(PLAN_PROMPT), user, schema=PLAN_SCHEMA, max_tokens=1024)
        result = await self._ask(prompt, state)
        plan = None if result is None else read_plan(result.text, question=question.text)
        by_rules = plan is None
        if plan is None:
            plan = plan_by_rules(question.text)
        tools = [call.tool for call in plan.calls]
        return NodeOutput(
            update={"plan": plan, "attempts": 0},
            summary={"topic": plan.topic, "tools": tools, "by_rules": by_rules},
        )

    async def refuse(self, state: EprState) -> NodeOutput:
        """Answer politely that this is not our subject (FR-QA-04)."""
        answer = _answer(state, texts.REFUSAL[state["question"].lang], refused=True)
        return NodeOutput(update={"answer": answer})

    async def run_tools(self, state: EprState) -> NodeOutput:
        """Look up the figures of this company and the matching clauses."""
        question = state["question"]
        facts: dict[str, Fact] = {}
        # The question itself is searched too: a small model may write a poor search text.
        queries = [question.text]
        for call in state["plan"].calls:
            if call.tool == "search_clauses":
                queries.append(call.query or question.text)
                continue
            if call.tool == "get_progress":
                rows = await self._facts.progress(
                    question.company_id, year=call.year, category=call.category
                )
            else:
                rows = await self._facts.ledger_summary(question.company_id, month=call.month)
            for fact in rows:
                facts.setdefault(fact.name, fact)
        kept = await self._search(queries, question.lang)
        english = (
            {clause.ref: clause.text for clause in kept}
            if question.lang == "en"
            else await self._retriever.translations([clause.ref for clause in kept])
        )
        return NodeOutput(
            update={"facts": tuple(facts.values()), "clauses": kept, "english": english},
            summary={"facts": len(facts), "clauses": [clause.ref for clause in kept]},
        )

    async def _search(self, queries: list[str], lang: Lang) -> tuple[Clause, ...]:
        """The best clause of every search, then the second best of every search, and so on."""
        rankings = [
            await self._retriever.search(query, lang=lang, k=MAX_CLAUSES)
            for query in dict.fromkeys(queries)
        ]
        merged: dict[str, Clause] = {}
        for same_place in zip_longest(*rankings):
            for clause in same_place:
                if clause is not None:
                    merged.setdefault(clause.ref, clause)
        return tuple(merged.values())[:MAX_CLAUSES]

    async def draft(self, state: EprState) -> NodeOutput:
        """Let the language model write an answer from the facts and clauses."""
        question = state["question"]
        if question.lang not in self._writes:
            return NodeOutput(update={"draft": None}, summary={"written": False})
        data: dict[str, object] = {
            "question": question.text,
            "answer_language": _LANGUAGE[question.lang],
            "facts": [{"name": f.name, "value": f.as_text} for f in state["facts"]],
            "clauses": [_shown(clause, state["english"]) for clause in state["clauses"]],
        }
        if (report := state.get("report")) is not None:
            data["problems_with_last_draft"] = problems(report, language=_LANGUAGE[question.lang])
        prompt = LlmPrompt(load_prompt(ANSWER_PROMPT), json.dumps(data, ensure_ascii=False))
        result = await self._ask(prompt, state)
        if result is None:
            return NodeOutput(update={"draft": None}, summary={"written": False}, ok=False)
        return NodeOutput(
            update={
                "draft": _clean(result.text),
                "model": result.model,
                "attempts": state["attempts"] + 1,
            },
            summary={"written": True, "model": result.model, "prompt": ANSWER_PROMPT},
        )

    async def check(self, state: EprState) -> NodeOutput:
        """Check every number and every citation of the draft."""
        draft = state["draft"] or ""
        if draft == NO_ANSWER:
            return NodeOutput(update={"report": GuardReport()}, summary={"no_answer": True})
        report = check_draft(
            draft,
            facts=state["facts"],
            clauses={c.ref: f"{c.heading}. {c.text}" for c in state["clauses"]},
            citation_needed=about_rule(state),
            lang=state["question"].lang,
        )
        return NodeOutput(
            update={"report": report},
            summary={
                "passed": report.ok,
                "stray_numbers": len(report.stray_numbers),
                "unknown_refs": len(report.unknown_refs),
                "missing_citation": report.missing_citation,
                "false_success": report.false_success,
                "wrong_language": report.wrong_language,
            },
            ok=report.ok,
        )

    async def compare(self, state: EprState) -> NodeOutput:
        """Ask whether the answer says the same as the clauses it cites.

        The numbers can be right while a "not" is lost. A draft that could not be compared is not
        shown: the person gets the clauses themselves.
        """
        draft, english = state["draft"] or "", state["english"]
        cited = [ref for ref in find_citations(draft) if ref in english]
        data = {
            "question": state["question"].text,
            "clauses": [{"ref": ref, "text": english[ref]} for ref in cited],
            "facts": [{"name": f.name, "value": f.as_text} for f in state["facts"]],
            "answer": draft,
        }
        prompt = LlmPrompt(
            load_prompt(CHECK_PROMPT), json.dumps(data, ensure_ascii=False), schema=CHECK_SCHEMA
        )
        result = await self._ask(prompt, state)
        verdict = None if result is None else _read_verdict(result.text)
        if verdict is None:
            return NodeOutput(update={"draft": None}, summary={"compared": False}, ok=False)
        same, law_says = verdict
        report = state["report"] if same else replace(state["report"], law_says=law_says)
        return NodeOutput(
            update={"report": report}, summary={"compared": True, "same": same}, ok=same
        )

    async def finish(self, state: EprState) -> NodeOutput:
        """Hand over the checked draft."""
        draft = state["draft"] or ""
        if draft == NO_ANSWER:
            draft = texts.not_found(state["clauses"], state["question"].lang)
        return NodeOutput(update={"answer": _answer(state, draft)})

    async def fallback(self, state: EprState) -> NodeOutput:
        """Answer with the facts and the best clause as they are (FR-QA-02)."""
        question = state["question"]
        # A question about a rule gets the rule, not the figures the model looked up as well.
        about_rule = plan_by_rules(question.text).topic == "rule" and bool(state["clauses"])
        facts = () if about_rule else state["facts"]
        text = texts.answer_from_data(
            facts, state["clauses"], question.lang, question=question.text
        )
        return NodeOutput(update={"answer": _answer(state, text, fallback=True)})

    async def _ask(self, prompt: LlmPrompt, state: EprState) -> LlmResult | None:
        left = state["deadline"] - self._now()
        if left < _MIN_TIME_LEFT_S:
            return None
        try:
            async with asyncio.timeout(left):
                return await self._llm.generate(prompt)
        except (LlmUnavailableError, TimeoutError):
            return None


def gave_up(state: EprState) -> bool:
    """The model found no answer although this question is about figures, which we do have."""
    return state["draft"] == NO_ANSWER and state["plan"].topic != "rule" and bool(state["facts"])


def needs_comparing(state: EprState) -> bool:
    """Whether the draft is an answer about the law. Figures alone are checked as numbers."""
    draft = state["draft"] or ""
    if draft == NO_ANSWER or not find_citations(draft):
        return False
    return about_rule(state)


def about_rule(state: EprState) -> bool:
    """Whether the question is about the guideline, for the model or for the keyword rules."""
    return "rule" in (state["plan"].topic, plan_by_rules(state["question"].text).topic)


def _shown(clause: Clause, english: Mapping[str, str]) -> dict[str, str]:
    """Small models understand the translation far better than the legal Bangla."""
    text = english.get(clause.ref, clause.text)
    return {"ref": clause.ref, "heading": clause.heading, "text": text}


def _read_verdict(text: str) -> tuple[bool, str] | None:
    try:
        data = json.loads(text)
        verdict, law_says = data["verdict"], str(data["law_says"])
    except (ValueError, KeyError, TypeError):
        return None
    if verdict not in ("same", "different"):
        return None
    return verdict == "same", law_says or "something else"


def _clean(text: str) -> str:
    """Small models sometimes add NO_ANSWER to a real answer. Alone, it means no answer."""
    rest = re.sub(NO_ANSWER, " ", text, flags=re.IGNORECASE).strip()
    if rest != text.strip() and not any(char.isalnum() for char in rest):
        return NO_ANSWER
    return rest


def problems(report: GuardReport, *, language: str) -> list[str]:
    """Tell the model what was wrong, so that the next draft can be better."""
    found = []
    if report.stray_numbers:
        numbers = ", ".join(report.stray_numbers)
        found.append(f"These numbers or their units are not in the data: {numbers}")
    if report.unknown_refs:
        found.append(f"These refs do not exist: {', '.join(report.unknown_refs)}")
    if report.missing_citation:
        found.append("There was no ref in square brackets")
    if report.false_success:
        found.append("It said that a target is reached, but every progress is below 100%")
    if report.law_says:
        found.append(f"It does not say what the clauses say: {report.law_says}")
    if report.wrong_language:
        found.append(f"It was not written in {language}")
    if report.empty:
        found.append("It was empty")
    return found


def _answer(
    state: EprState, text: str, *, fallback: bool = False, refused: bool = False
) -> AssistantAnswer:
    clauses = {clause.ref: clause for clause in state.get("clauses", ())}
    plan = state["plan"]
    return AssistantAnswer(
        text=text,
        citations=tuple(clauses[ref] for ref in find_citations(text) if ref in clauses),
        facts=state.get("facts", ()),
        # Only text that passed the guards, or that we wrote ourselves, gets this far.
        numbers_ok=True,
        citations_ok=True,
        attempts=state["attempts"],
        fallback=fallback,
        refused=refused,
        model=NO_MODEL if fallback or refused else state.get("model", NO_MODEL),
        tools=tuple(dict.fromkeys(call.tool for call in plan.calls)),
    )
