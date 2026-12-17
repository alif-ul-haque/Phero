"""State of one question. It lives only as long as the question; nothing is saved."""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from phero.application.ports.assistant import AssistantAnswer, AssistantQuestion, Clause
from phero.domain.services.answer_guards import Fact, GuardReport
from phero.infrastructure.ai.agent.epr.plan import Plan
from phero.infrastructure.ai.utils.telemetry import StepLog


class EprInput(TypedDict):
    """What must be known before the first step runs."""

    question: AssistantQuestion
    # Moment after which the language model is not asked any more.
    deadline: float


class EprState(EprInput, total=False):
    """Input plus what each step adds."""

    plan: Plan
    facts: tuple[Fact, ...]
    clauses: tuple[Clause, ...]
    # English text of the clauses. Small models understand it better than legal Bangla.
    english: dict[str, str]
    draft: str | None
    model: str
    attempts: int
    report: GuardReport
    answer: AssistantAnswer
    steps: Annotated[list[StepLog], operator.add]
