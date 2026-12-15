"""In-memory fake implementing OutboxRepository."""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from phero.application.ports.outbox import OutboxMessage
from phero.domain.errors import NotFoundError
from phero.domain.values import OutboxStatus, OutboxTopic


class FakeOutboxRepository:
    """In-memory transactional outbox supporting claim, done, retry, and rollback."""

    def __init__(self) -> None:
        self._messages: dict[UUID, OutboxMessage] = {}

    def snapshot(self) -> dict[UUID, OutboxMessage]:
        return copy.deepcopy(self._messages)

    def restore(self, snapshot: dict[UUID, OutboxMessage]) -> None:
        self._messages = snapshot

    async def enqueue(self, topic: OutboxTopic, payload: dict[str, Any]) -> OutboxMessage:
        msg = OutboxMessage(
            id=uuid4(),
            topic=topic,
            payload=copy.deepcopy(payload),
            status=OutboxStatus.PENDING,
            attempts=0,
            available_at=datetime.now(UTC),
            processed_at=None,
        )
        self._messages[msg.id] = msg
        return msg

    async def claim_batch(self, limit: int = 10) -> list[OutboxMessage]:
        now = datetime.now(UTC)
        claimed: list[OutboxMessage] = []
        for msg_id, msg in list(self._messages.items()):
            if len(claimed) >= limit:
                break
            if msg.status == OutboxStatus.PENDING and msg.available_at <= now:
                updated = OutboxMessage(
                    id=msg.id,
                    topic=msg.topic,
                    payload=msg.payload,
                    status=OutboxStatus.PROCESSING,
                    attempts=msg.attempts + 1,
                    available_at=msg.available_at,
                    processed_at=None,
                )
                self._messages[msg_id] = updated
                claimed.append(updated)
        return claimed

    async def mark_done(self, message_id: UUID) -> None:
        msg = self._messages.get(message_id)
        if msg is None:
            raise NotFoundError(f"Outbox message not found: {message_id}")
        self._messages[message_id] = OutboxMessage(
            id=msg.id,
            topic=msg.topic,
            payload=msg.payload,
            status=OutboxStatus.DONE,
            attempts=msg.attempts,
            available_at=msg.available_at,
            processed_at=datetime.now(UTC),
        )

    async def mark_failed(self, message_id: UUID, *, retry_after_s: int) -> None:
        msg = self._messages.get(message_id)
        if msg is None:
            raise NotFoundError(f"Outbox message not found: {message_id}")
        self._messages[message_id] = OutboxMessage(
            id=msg.id,
            topic=msg.topic,
            payload=msg.payload,
            status=OutboxStatus.PENDING,
            attempts=msg.attempts,
            available_at=datetime.now(UTC) + timedelta(seconds=retry_after_s),
            processed_at=None,
        )
