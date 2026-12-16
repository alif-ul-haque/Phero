"""Times every agent step; the log feeds live progress (SSE) and latency numbers (E5)."""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class StepLog:
    """One finished step, shaped like a row of `agent_steps`."""

    node: str
    started_at: datetime
    duration_ms: int
    ok: bool
    summary: dict[str, Any]


@dataclass(frozen=True, slots=True)
class NodeOutput:
    """What a step returns: its state update plus a small summary for people to read."""

    update: dict[str, Any] = field(default_factory=dict)
    summary: dict[str, Any] = field(default_factory=dict)
    ok: bool = True


class GraphNode[StateT](Protocol):
    """A step in the form LangGraph calls it."""

    def __call__(self, state: StateT) -> Awaitable[dict[str, Any]]: ...


def logged[StateT](
    name: str,
    node: Callable[[StateT], Awaitable[NodeOutput]],
) -> GraphNode[StateT]:
    """Wrap a step so its timing is added to `steps`. A paused step is logged once it resumes."""

    async def run(state: StateT) -> dict[str, Any]:
        started_at = datetime.now(UTC)
        start = time.perf_counter()
        output = await node(state)
        step = StepLog(
            node=name,
            started_at=started_at,
            duration_ms=round((time.perf_counter() - start) * 1000),
            ok=output.ok,
            summary=output.summary,
        )
        return {**output.update, "steps": [step]}

    run.__name__ = name
    return run
