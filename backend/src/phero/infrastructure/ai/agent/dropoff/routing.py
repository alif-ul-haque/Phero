"""Where the drop-off agent goes next. Pure functions of the state, so easy to test."""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from phero.domain.services.decision_policy import Decision
from phero.infrastructure.ai.agent.dropoff.state import DropoffState

QualityRoute = Literal["ok", "retake", "give_up"]


def after_quality(max_retakes: int) -> Callable[[DropoffState], QualityRoute]:
    """Good photo -> continue; bad photo -> ask again while retakes are left."""

    def route(state: DropoffState) -> QualityRoute:
        if state["quality"].ok:
            return "ok"
        return "retake" if state["retakes"] < max_retakes else "give_up"

    return route


def after_decide(state: DropoffState) -> Decision:
    return state["decision"]


def after_review(state: DropoffState) -> Literal["approve", "reject"]:
    """Only an explicit approval pays; a missing review counts as a rejection."""
    review = state.get("review")
    return "approve" if review is not None and review.decision == "approve" else "reject"
