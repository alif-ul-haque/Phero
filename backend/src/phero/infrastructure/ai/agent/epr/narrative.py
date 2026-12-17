"""Writes the summary paragraph of the EPR report, with every number checked (AG-07, FR-EPR-05)."""

from __future__ import annotations

import asyncio
import json
import re
from decimal import Decimal

import structlog

from phero.application.ports.assistant import Llm, LlmPrompt, LlmUnavailableError
from phero.domain.services.answer_guards import Fact, GuardReport, check_draft
from phero.domain.services.epr_report import EprReportDocument
from phero.infrastructure.ai.agent.epr.nodes import problems
from phero.infrastructure.ai.prompts import load_prompt
from phero.infrastructure.ai.tools.epr_facts import category_facts, plain

NARRATIVE_PROMPT = "narrative.v1"
# A judgement cannot be checked, so an official report may not contain one. A small model once
# wrote "surpassing the target by 101.8%" for a progress of 101.8%: right number, false sentence.
_JUDGEMENT = re.compile(
    r"\b(?:achiev|met\b|meets?\b|meeting|reach|exceed|surpass|fulfil|compl(?:y|ies|ied|ian)|"
    r"satisf|success|fail|miss(?:ed|es)?\b|short(?:fall)?\b|on track|behind|ahead|violat|"
    r"guarantee)",
    re.IGNORECASE,
)
_MAX_LENGTH = 1200

_logger = structlog.get_logger(__name__)


class LlmReportNarrator:
    """Returns checked text, or None when the template must be used."""

    def __init__(self, llm: Llm, *, budget_s: float, max_drafts: int = 3) -> None:
        self._llm = llm
        self._budget_s = budget_s
        self._max_drafts = max_drafts

    async def write(self, doc: EprReportDocument) -> str | None:
        try:
            async with asyncio.timeout(self._budget_s):
                return await self._write(doc)
        except (LlmUnavailableError, TimeoutError):
            return None

    async def _write(self, doc: EprReportDocument) -> str | None:
        facts = report_facts(doc)
        data: dict[str, object] = {
            "facts": [{"name": fact.name, "value": fact.as_text} for fact in facts]
        }
        for attempt in range(1, self._max_drafts + 1):
            prompt = LlmPrompt(load_prompt(NARRATIVE_PROMPT), json.dumps(data, ensure_ascii=False))
            result = await self._llm.generate(prompt)
            draft = " ".join(result.text.split())
            report = check_draft(draft, facts=facts, clauses={}, citation_needed=False, lang="en")
            found = _problems(report, draft)
            if not found:
                return f"[Written by AI ({result.model}), every number checked] {draft}"
            _logger.info("report_narrative_rejected", attempt=attempt, problems=len(found))
            data["problems_with_last_draft"] = found
        return None


def _problems(report: GuardReport, draft: str) -> list[str]:
    found = problems(report, language="English")
    if words := sorted({match.group().lower() for match in _JUDGEMENT.finditer(draft)}):
        found.append(f"It judged the result. Do not use words like: {', '.join(words)}")
    if len(draft) > _MAX_LENGTH:
        found.append("It was too long")
    return found


def report_facts(doc: EprReportDocument) -> list[Fact]:
    """The figures of the report. The company name stays here and is not sent to the model."""
    total = sum((row.collected_kg for row in doc.categories), Decimal(0))
    facts = [
        Fact("epr_year", str(doc.epr_year), "count"),
        Fact("total_collected_kg", plain(total), "kg"),
        Fact("unattributed_kg_all_brands", plain(doc.unattributed_kg), "kg"),
    ]
    for row in doc.categories:
        if row.target_kg > 0 or row.collected_kg > 0:
            facts += category_facts(row)
    return facts
