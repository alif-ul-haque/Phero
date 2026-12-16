"""SQLAlchemy implementation of AgentTelemetryRepository for agent_runs and agent_steps."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.pipeline import AgentStepRecord
from phero.domain.errors import NotFoundError
from phero.infrastructure.db.orm import AgentRunOrm, AgentStepOrm


class SqlAlchemyAgentTelemetryRepository:
    """Persists agent_runs/agent_steps and streams steps for a dropoff_id over SSE."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def start_run(
        self,
        *,
        graph: str,
        thread_id: str,
        entity_id: UUID | None = None,
    ) -> UUID:
        run_id = uuid4()
        async with self._session_factory() as session:
            session.add(
                AgentRunOrm(
                    id=run_id,
                    graph=graph,
                    thread_id=thread_id,
                    entity_id=entity_id,
                    status="running",
                )
            )
            await session.commit()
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
        async with self._session_factory() as session:
            row = AgentStepOrm(
                run_id=run_id,
                node=node,
                started_at=started_at,
                duration_ms=duration_ms,
                ok=ok,
                summary=dict(summary) if summary is not None else {},
            )
            session.add(row)
            await session.flush()
            record = AgentStepRecord(
                id=row.id,
                node=row.node,
                started_at=row.started_at,
                duration_ms=row.duration_ms,
                ok=row.ok,
                summary=dict(row.summary),
            )
            await session.commit()
            return record

    async def finish_run(
        self,
        run_id: UUID,
        *,
        status: str,
        total_ms: int,
        outcome: str | None = None,
        error: str | None = None,
    ) -> None:
        async with self._session_factory() as session:
            row = await session.get(AgentRunOrm, run_id)
            if row is None:
                raise NotFoundError(f"Agent run not found: {run_id}")
            row.status = status
            row.finished_at = datetime.now(UTC)
            row.total_ms = total_ms
            row.outcome = outcome
            row.error = error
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
