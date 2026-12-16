"""In-memory fakes for AgentTelemetryRepository and DropoffPipeline."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from phero.application.ports.pipeline import AgentStepRecord
from phero.application.ports.uow import UnitOfWork
from phero.domain.values import DropoffStatus, Taka


class FakeAgentTelemetryRepository:
    """In-memory agent_steps store keyed by dropoff_id."""

    def __init__(self) -> None:
        self._steps: dict[UUID, list[AgentStepRecord]] = {}
        self._next_id = 0

    def record_step(
        self,
        dropoff_id: UUID,
        *,
        node: str,
        duration_ms: int,
        ok: bool = True,
        summary: dict[str, Any] | None = None,
    ) -> AgentStepRecord:
        self._next_id += 1
        step = AgentStepRecord(
            id=self._next_id,
            node=node,
            started_at=datetime.now(UTC),
            duration_ms=duration_ms,
            ok=ok,
            summary=summary or {},
        )
        self._steps.setdefault(dropoff_id, []).append(step)
        return step

    async def list_steps_for_dropoff(
        self,
        dropoff_id: UUID,
        *,
        after_id: int = 0,
    ) -> list[AgentStepRecord]:
        return [s for s in self._steps.get(dropoff_id, []) if s.id > after_id]


class FakeDropoffPipeline:
    """Records start/resume calls and optionally simulates agent_steps + PAID transition."""

    def __init__(
        self,
        *,
        uow_factory: Callable[[], UnitOfWork] | None = None,
        telemetry_repo: FakeAgentTelemetryRepository | None = None,
        auto_complete: bool = True,
    ) -> None:
        self._uow_factory = uow_factory
        self._telemetry_repo = telemetry_repo
        self._auto_complete = auto_complete
        self.started_ids: list[UUID] = []
        self.resumed_calls: list[tuple[UUID, dict[str, Any]]] = []

    async def start(self, dropoff_id: UUID) -> None:
        self.started_ids.append(dropoff_id)
        if not self._auto_complete:
            return
        if self._telemetry_repo is not None:
            self._telemetry_repo.record_step(
                dropoff_id,
                node="quality_gate",
                duration_ms=48,
                summary={"mat_found": True},
            )
            self._telemetry_repo.record_step(
                dropoff_id,
                node="detect",
                duration_ms=412,
                summary={"items": 24, "by_class": {"sachet_packet": 17, "polythene_film": 4}},
            )
        if self._uow_factory is not None:
            async with self._uow_factory() as uow:
                await uow.dropoffs.update_decision(
                    dropoff_id,
                    status=DropoffStatus.PAID,
                    reasons=(),
                    decided_at=datetime.now(UTC),
                    payout_bdt=Taka(Decimal("34.00")),
                    commission_bdt=Taka(Decimal("8.40")),
                )
                await uow.commit()

    async def resume(self, dropoff_id: UUID, payload: dict[str, Any]) -> None:
        self.resumed_calls.append((dropoff_id, payload))
