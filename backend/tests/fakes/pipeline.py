"""In-memory fakes for AgentTelemetryRepository and DropoffPipeline."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from phero.application.ports.pipeline import AgentStepRecord
from phero.application.ports.uow import UnitOfWork
from phero.domain.errors import NotFoundError
from phero.domain.values import DropoffStatus, Taka


class FakeAgentTelemetryRepository:
    """In-memory agent_runs and agent_steps store conforming to AgentTelemetryRepository."""

    def __init__(self) -> None:
        self._runs: dict[UUID, dict[str, Any]] = {}
        self._steps_by_run: dict[UUID, list[AgentStepRecord]] = {}
        self._next_id = 0

    async def start_run(
        self,
        *,
        graph: str,
        thread_id: str,
        entity_id: UUID | None = None,
    ) -> UUID:
        run_id = uuid4()
        self._runs[run_id] = {
            "id": run_id,
            "graph": graph,
            "thread_id": thread_id,
            "entity_id": entity_id,
            "status": "running",
            "started_at": datetime.now(UTC),
            "finished_at": None,
            "total_ms": None,
            "outcome": None,
            "error": None,
        }
        self._steps_by_run[run_id] = []
        return run_id

    async def record_step(
        self,
        run_id: UUID,
        *,
        node: str,
        started_at: datetime,
        duration_ms: int,
        ok: bool,
        summary: dict[str, Any] | None = None,
    ) -> AgentStepRecord:
        if run_id not in self._runs:
            raise NotFoundError(f"Agent run not found: {run_id}")
        self._next_id += 1
        step = AgentStepRecord(
            id=self._next_id,
            node=node,
            started_at=started_at,
            duration_ms=duration_ms,
            ok=ok,
            summary=dict(summary) if summary is not None else {},
        )
        self._steps_by_run[run_id].append(step)
        return step

    async def finish_run(
        self,
        run_id: UUID,
        *,
        status: str,
        total_ms: int,
        outcome: str | None = None,
        error: str | None = None,
    ) -> None:
        run = self._runs.get(run_id)
        if run is None:
            raise NotFoundError(f"Agent run not found: {run_id}")
        run["status"] = status
        run["finished_at"] = datetime.now(UTC)
        run["total_ms"] = total_ms
        run["outcome"] = outcome
        run["error"] = error

    async def list_steps_for_dropoff(
        self,
        dropoff_id: UUID,
        *,
        after_id: int = 0,
    ) -> list[AgentStepRecord]:
        steps: list[AgentStepRecord] = []
        for run_id, run in self._runs.items():
            if run["entity_id"] == dropoff_id:
                steps.extend(s for s in self._steps_by_run.get(run_id, []) if s.id > after_id)
        steps.sort(key=lambda s: s.id)
        return steps

    def get_run(self, run_id: UUID) -> dict[str, Any] | None:
        run = self._runs.get(run_id)
        return dict(run) if run is not None else None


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
            now = datetime.now(UTC)
            run_id = await self._telemetry_repo.start_run(
                graph="dropoff_agent",
                thread_id=f"dropoff:{dropoff_id}",
                entity_id=dropoff_id,
            )
            await self._telemetry_repo.record_step(
                run_id,
                node="quality_gate",
                started_at=now,
                duration_ms=48,
                ok=True,
                summary={"mat_found": True},
            )
            await self._telemetry_repo.record_step(
                run_id,
                node="detect",
                started_at=now,
                duration_ms=412,
                ok=True,
                summary={"items": 24, "by_class": {"sachet_packet": 17, "polythene_film": 4}},
            )
            await self._telemetry_repo.finish_run(
                run_id,
                status="completed",
                total_ms=460,
                outcome="paid",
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
