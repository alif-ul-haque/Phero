"""Composition root wiring settings and concrete infrastructure adapters."""

from __future__ import annotations

from dataclasses import dataclass, field

from phero.application.ports.readiness import CheckStatus, ReadinessCheck
from phero.config import Settings
from phero.infrastructure.logging import configure_logging


@dataclass
class Container:
    """Dependency container owned by the FastAPI application lifespan."""

    settings: Settings
    readiness_checks: dict[str, ReadinessCheck] = field(default_factory=dict)
    is_started: bool = False

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        readiness_checks: dict[str, ReadinessCheck] | None = None,
    ) -> Container:
        """Build the application container from Settings."""
        return cls(
            settings=settings,
            readiness_checks=dict(readiness_checks) if readiness_checks is not None else {},
        )

    async def startup(self) -> None:
        """Initialize long-lived resources (DB engine, storage, models in later steps)."""
        configure_logging(self.settings.log_level)
        self.is_started = True

    async def shutdown(self) -> None:
        """Release long-lived resources cleanly."""
        self.is_started = False

    async def check_readiness(self) -> tuple[bool, dict[str, CheckStatus]]:
        """Run all registered readiness checks and return (all_ok, per_check_results)."""
        if not self.is_started:
            return False, {"lifespan": CheckStatus(ok=False, detail="Application not started")}

        results: dict[str, CheckStatus] = {}
        all_ok = True
        for name, probe in self.readiness_checks.items():
            try:
                status = await probe.check()
            except Exception as exc:  # pragma: no cover - defensive guard
                status = CheckStatus(ok=False, detail=str(exc))
            results[name] = status
            if not status.ok:
                all_ok = False
        return all_ok, results
