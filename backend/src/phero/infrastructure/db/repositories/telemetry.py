"""SQLAlchemy agent telemetry: the agent writes runs and steps, SSE reads the steps."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.pipeline import AgentStepRecord, NodeLatency
from phero.infrastructure.db.orm import AgentRunOrm, AgentStepOrm


class SqlAlchemyAgentTelemetryRepository:
    """Implements AgentRunRecorder (write) and AgentTelemetryRepository (read)."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def start_run(self, *, graph: str, thread_id: str, entity_id: UUID) -> UUID:
        now = datetime.now(UTC)
        run_id = uuid4()
        async with self._session_factory() as session:
            await session.execute(
                update(AgentRunOrm)
                .where(AgentRunOrm.thread_id == thread_id, AgentRunOrm.status == "running")
                .values(status="interrupted", finished_at=now)
            )
            session.add(
                AgentRunOrm(
                    id=run_id,
                    graph=graph,
                    thread_id=thread_id,
                    entity_id=entity_id,
                    status="running",
                    started_at=now,
                )
            )
            await session.commit()
        return run_id

    async def add_step(
        self,
        run_id: UUID,
        *,
        node: str,
        started_at: datetime,
        duration_ms: int,
        ok: bool,
        summary: dict[str, Any],
    ) -> None:
        async with self._session_factory() as session:
            session.add(
                AgentStepOrm(
                    run_id=run_id,
                    node=node,
                    started_at=started_at,
                    duration_ms=duration_ms,
                    ok=ok,
                    summary=summary,
                )
            )
            await session.commit()

    async def finish_run(
        self,
        run_id: UUID,
        *,
        status: str,
        outcome: str | None = None,
        error: str | None = None,
    ) -> None:
        async with self._session_factory() as session:
            run = await session.get(AgentRunOrm, run_id)
            if run is None:
                return
            now = datetime.now(UTC)
            run.status = status
            run.outcome = outcome
            run.error = error
            run.finished_at = now
            run.total_ms = round((now - run.started_at).total_seconds() * 1000)
            await session.commit()

    async def list_steps_for_dropoff(
        self,
        dropoff_id: UUID,
        *,
        after_id: int = 0,
    ) -> list[AgentStepRecord]:
        async with self._session_factory() as session:
            stmt = (
                select(AgentStepOrm)
                .join(AgentRunOrm, AgentRunOrm.id == AgentStepOrm.run_id)
                .where(
                    AgentRunOrm.entity_id == dropoff_id,
                    AgentStepOrm.id > after_id,
                )
                .order_by(AgentStepOrm.id.asc())
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [
                AgentStepRecord(
                    id=row.id,
                    node=row.node,
                    started_at=row.started_at,
                    duration_ms=row.duration_ms,
                    ok=row.ok,
                    summary=dict(row.summary),
                )
                for row in rows
            ]

    async def latency_by_node(self, *, graph: str, since: datetime) -> list[NodeLatency]:
        def share(of_runs: float) -> Any:
            # A measured time, never a value between two of them
            return func.percentile_disc(of_runs).within_group(AgentStepOrm.duration_ms)

        median = share(0.5)
        stmt = (
            select(AgentStepOrm.node, func.count(), median, share(0.95))
            .join(AgentRunOrm, AgentRunOrm.id == AgentStepOrm.run_id)
            .where(AgentRunOrm.graph == graph, AgentStepOrm.started_at >= since)
            .group_by(AgentStepOrm.node)
            .order_by(median.desc(), AgentStepOrm.node)
        )
        async with self._session_factory() as session:
            rows = (await session.execute(stmt)).all()
        return [NodeLatency(node, runs, middle, p95) for node, runs, middle, p95 in rows]
