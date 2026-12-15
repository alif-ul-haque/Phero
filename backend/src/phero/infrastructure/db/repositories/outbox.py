"""SQLAlchemy 2.0 implementation of OutboxRepository using FOR UPDATE SKIP LOCKED."""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from phero.application.ports.outbox import OutboxMessage
from phero.domain.errors import NotFoundError
from phero.domain.values import OutboxStatus, OutboxTopic
from phero.infrastructure.db.orm import OutboxOrm


def _to_message(row: OutboxOrm) -> OutboxMessage:
    return OutboxMessage(
        id=row.id,
        topic=OutboxTopic(row.topic),
        payload=copy.deepcopy(row.payload),
        status=OutboxStatus(row.status),
        attempts=row.attempts,
        available_at=row.available_at,
        processed_at=row.processed_at,
    )


class SqlAlchemyOutboxRepository:
    """PostgreSQL transactional outbox claimed concurrently via FOR UPDATE SKIP LOCKED."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def enqueue(self, topic: OutboxTopic, payload: dict[str, Any]) -> OutboxMessage:
        now = datetime.now(UTC)
        row = OutboxOrm(
            id=uuid4(),
            topic=topic.value,
            payload=copy.deepcopy(payload),
            status=OutboxStatus.PENDING.value,
            attempts=0,
            available_at=now,
            processed_at=None,
        )
        self._session.add(row)
        await self._session.flush()
        return _to_message(row)

    async def claim_batch(self, limit: int = 10) -> list[OutboxMessage]:
        now = datetime.now(UTC)
        stmt = (
            select(OutboxOrm)
            .where(
                OutboxOrm.status == OutboxStatus.PENDING.value,
                OutboxOrm.available_at <= now,
            )
            .order_by(OutboxOrm.available_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        for row in rows:
            row.status = OutboxStatus.PROCESSING.value
            row.attempts += 1
        await self._session.flush()
        return [_to_message(row) for row in rows]

    async def mark_done(self, message_id: UUID) -> None:
        row = await self._session.get(OutboxOrm, message_id)
        if row is None:
            raise NotFoundError(f"Outbox message not found: {message_id}")
        row.status = OutboxStatus.DONE.value
        row.processed_at = datetime.now(UTC)
        await self._session.flush()

    async def mark_failed(self, message_id: UUID, *, retry_after_s: int) -> None:
        row = await self._session.get(OutboxOrm, message_id)
        if row is None:
            raise NotFoundError(f"Outbox message not found: {message_id}")
        row.status = OutboxStatus.PENDING.value
        row.available_at = datetime.now(UTC) + timedelta(seconds=retry_after_s)
        await self._session.flush()
