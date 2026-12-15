"""Readiness check port used by /readyz without coupling presentation to infrastructure."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class CheckStatus:
    """Outcome of a single subsystem readiness probe."""

    ok: bool
    detail: str | None = None


class ReadinessCheck(Protocol):
    """Port for an async subsystem readiness check (DB, object storage, models)."""

    async def check(self) -> CheckStatus: ...
