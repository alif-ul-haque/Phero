"""Builds the drop-off agent graph (buildplan §4.3).

Two small steps are added to the plan's diagram: `mark_retake` and `mark_held`. LangGraph re-runs
a paused step from its top when it resumes, so the database writes that announce a pause must
sit in a step of their own, before the one that pauses.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from phero.domain.services.decision_policy import Decision
from phero.infrastructure.ai.agent.dropoff.nodes import DropoffNodes
from phero.infrastructure.ai.agent.dropoff.routing import (
    after_decide,
    after_quality,
    after_review,
)
from phero.infrastructure.ai.agent.dropoff.state import DropoffState
from phero.infrastructure.ai.utils.telemetry import NodeOutput, logged

NODE_NAMES = (
    "quality_gate",
    "mark_retake",
    "request_retake",
    "detect",
    "attribute_brands",
    "check_weight",
    "check_integrity",
    "decide",
    "mark_held",
    "human_review",
    "accept",
    "payout",
    "close_blocked",
    "close_rejected",
    "notify",
)


def build_dropoff_agent(
    nodes: DropoffNodes,
    *,
    checkpointer: BaseCheckpointSaver[Any],
) -> CompiledStateGraph[DropoffState, Any, Any, Any]:
    """Connect the steps and compile the agent. One thread id per drop-off."""
    graph = StateGraph(DropoffState)
    for name in NODE_NAMES:
        step: Callable[[DropoffState], Awaitable[NodeOutput]] = getattr(nodes, name)
        graph.add_node(name, logged(name, step))

    graph.add_edge(START, "quality_gate")
    graph.add_conditional_edges(
        "quality_gate",
        after_quality(nodes.rules.max_retakes),
        {"ok": "detect", "retake": "mark_retake", "give_up": "decide"},
    )
    graph.add_edge("mark_retake", "request_retake")
    graph.add_edge("request_retake", "quality_gate")

    graph.add_edge("detect", "attribute_brands")
    graph.add_edge("attribute_brands", "check_weight")
    graph.add_edge("check_weight", "check_integrity")
    graph.add_edge("check_integrity", "decide")

    graph.add_conditional_edges(
        "decide",
        after_decide,
        {
            Decision.PAY: "accept",
            Decision.HOLD: "mark_held",
            Decision.BLOCK: "close_blocked",
            Decision.RETAKE: "mark_retake",
        },
    )
    graph.add_edge("mark_held", "human_review")
    graph.add_conditional_edges(
        "human_review",
        after_review,
        {"approve": "accept", "reject": "close_rejected"},
    )

    graph.add_edge("accept", "payout")
    graph.add_edge("payout", "notify")
    graph.add_edge("close_blocked", "notify")
    graph.add_edge("close_rejected", "notify")
    graph.add_edge("notify", END)
    return graph.compile(checkpointer=checkpointer)
