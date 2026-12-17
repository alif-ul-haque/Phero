"""Builds and runs the EPR assistant (buildplan §4.4)."""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable, Hashable
from typing import Any, cast
from uuid import UUID, uuid4

import structlog
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from phero.application.ports.assistant import AssistantAnswer, AssistantQuestion
from phero.application.ports.pipeline import AgentRunRecorder
from phero.infrastructure.ai.agent.epr.nodes import EprNodes, gave_up, needs_comparing
from phero.infrastructure.ai.agent.epr.state import EprState
from phero.infrastructure.ai.utils.telemetry import NodeOutput, StepLog, logged

GRAPH_NAME = "epr_assistant"
NODE_NAMES = ("plan", "refuse", "run_tools", "draft", "check", "compare", "finish", "fallback")

_logger = structlog.get_logger(__name__)


def after_plan(state: EprState) -> str:
    return "refuse" if state["plan"].topic == "off_topic" else "run_tools"


def after_draft(state: EprState) -> str:
    return "fallback" if state["draft"] is None else "check"


def after_check(max_drafts: int) -> Callable[[EprState], str]:
    def route(state: EprState) -> str:
        if gave_up(state):
            return "fallback"
        if state["report"].ok:
            return "compare" if needs_comparing(state) else "finish"
        return "draft" if state["attempts"] < max_drafts else "fallback"

    return route


def after_compare(max_drafts: int) -> Callable[[EprState], str]:
    def route(state: EprState) -> str:
        if state["draft"] is None:
            return "fallback"
        if state["report"].ok:
            return "finish"
        return "draft" if state["attempts"] < max_drafts else "fallback"

    return route


def build_epr_agent(nodes: EprNodes) -> CompiledStateGraph[EprState, Any, Any, Any]:
    """Connect the steps. Steps are prefixed, because a step may not share a name with a field."""
    graph = StateGraph(EprState)
    for name in NODE_NAMES:
        step: Callable[[EprState], Awaitable[NodeOutput]] = getattr(nodes, name)
        graph.add_node(f"{name}_step", logged(name, step))

    def to(*names: str) -> dict[Hashable, str]:
        return {name: f"{name}_step" for name in names}

    graph.add_edge(START, "plan_step")
    graph.add_conditional_edges("plan_step", after_plan, to("refuse", "run_tools"))
    graph.add_edge("run_tools_step", "draft_step")
    graph.add_conditional_edges("draft_step", after_draft, to("check", "fallback"))
    graph.add_conditional_edges(
        "check_step",
        after_check(nodes.max_drafts),
        to("compare", "finish", "draft", "fallback"),
    )
    graph.add_conditional_edges(
        "compare_step", after_compare(nodes.max_drafts), to("finish", "draft", "fallback")
    )
    for last in ("refuse", "finish", "fallback"):
        graph.add_edge(f"{last}_step", END)
    return graph.compile()


class LangGraphEprAssistant:
    """Implements `EprAssistant`. Every run is recorded in `agent_runs` and `agent_steps`."""

    def __init__(
        self,
        nodes: EprNodes,
        *,
        budget_s: float,
        recorder: AgentRunRecorder | None = None,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._agent = build_epr_agent(nodes)
        self._budget_s = budget_s
        self._recorder = recorder
        self._now = now

    async def answer(self, question: AssistantQuestion) -> AssistantAnswer:
        start: EprState = {"question": question, "deadline": self._now() + self._budget_s}
        run_id = await self._start_run()
        try:
            state = cast(EprState, await self._agent.ainvoke(start))
        except Exception as exc:
            await self._finish_run(run_id, [], status="failed", error=type(exc).__name__)
            raise
        answer = state["answer"]
        outcome = "refused" if answer.refused else "fallback" if answer.fallback else "answered"
        await self._finish_run(run_id, state["steps"], status="finished", outcome=outcome)
        return answer

    # A failure to keep the timings must not cost the person the answer.
    async def _start_run(self) -> UUID | None:
        if self._recorder is None:
            return None
        run = uuid4()
        try:
            return await self._recorder.start_run(
                graph=GRAPH_NAME, thread_id=str(run), entity_id=run
            )
        except Exception as exc:
            _logger.warning("assistant_run_not_recorded", error=type(exc).__name__)
            return None

    async def _finish_run(
        self,
        run_id: UUID | None,
        steps: list[StepLog],
        *,
        status: str,
        outcome: str | None = None,
        error: str | None = None,
    ) -> None:
        if self._recorder is None or run_id is None:
            return
        try:
            await self._recorder.finish_run(run_id, status=status, outcome=outcome, error=error)
            for step in steps:
                await self._recorder.add_step(
                    run_id,
                    node=step.node,
                    started_at=step.started_at,
                    duration_ms=step.duration_ms,
                    ok=step.ok,
                    summary=step.summary,
                )
        except Exception as exc:
            _logger.warning("assistant_run_not_recorded", error=type(exc).__name__)
