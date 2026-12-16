"""SQLAlchemy implementation of AgentTelemetryRepository reading agent_steps for SSE."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.pipeline import AgentStepRecord
from phero.infrastructure.db.orm import AgentRunOrm, AgentStepOrm


class SqlAlchemyAgentTelemetryRepository:
    """Queries agent_steps joined with agent_runs for a given dropoff_id."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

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
