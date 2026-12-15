"""Fake readiness probe implementing ReadinessCheck for tests."""

from __future__ import annotations

from phero.application.ports.readiness import CheckStatus


class FakeReadinessCheck:
    """Configurable in-memory readiness probe."""

    def __init__(self, *, ok: bool = True, detail: str | None = None) -> None:
        self.ok = ok
        self.detail = detail

    async def check(self) -> CheckStatus:
        return CheckStatus(ok=self.ok, detail=self.detail)
