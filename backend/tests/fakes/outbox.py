"""In-memory fake implementing OutboxRepository with delayed enqueue and stale reclaim."""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from phero.application.ports.outbox import DEFAULT_STALE_PROCESSING_AFTER_S, OutboxMessage
from phero.domain.errors import NotFoundError
from phero.domain.values import OutboxStatus, OutboxTopic


def _utc_now() -> datetime:
    return datetime.now(UTC)


class FakeOutboxRepository:
    """In-memory transactional outbox supporting delay, stale-processing reclaim, and rollback."""

    def __init__(self, *, clock: Callable[[], datetime] = _utc_now) -> None:
        self._messages: dict[UUID, OutboxMessage] = {}
        self._clock = clock

    def snapshot(self) -> dict[UUID, OutboxMessage]:
        return copy.deepcopy(self._messages)

    def restore(self, snapshot: dict[UUID, OutboxMessage]) -> None:
        self._messages = snapshot

    async def enqueue(
        self,
        topic: OutboxTopic,
        payload: dict[str, Any],
        *,
        delay_s: int = 0,
    ) -> OutboxMessage:
        now = self._clock()
        msg = OutboxMessage(
            id=uuid4(),
            topic=topic,
            payload=copy.deepcopy(payload),
            status=OutboxStatus.PENDING,
            attempts=0,
            available_at=now + timedelta(seconds=max(0, delay_s)),
            processed_at=None,
        )
        self._messages[msg.id] = msg
        return msg

    async def claim_batch(
        self,
        limit: int = 10,
        *,
        stale_processing_after_s: int = DEFAULT_STALE_PROCESSING_AFTER_S,
    ) -> list[OutboxMessage]:
        now = self._clock()
        stale_cutoff = now - timedelta(seconds=max(1, stale_processing_after_s))
        claimed: list[OutboxMessage] = []
        for msg_id, msg in list(self._messages.items()):
            if len(claimed) >= limit:
                break
            is_due_pending = msg.status == OutboxStatus.PENDING and msg.available_at <= now
            is_stale_processing = (
                msg.status == OutboxStatus.PROCESSING and msg.available_at <= stale_cutoff
            )
            if is_due_pending or is_stale_processing:
                updated = OutboxMessage(
                    id=msg.id,
                    topic=msg.topic,
                    payload=msg.payload,
                    status=OutboxStatus.PROCESSING,
                    attempts=msg.attempts + 1,
                    available_at=now,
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
            processed_at=self._clock(),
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
            available_at=self._clock() + timedelta(seconds=max(0, retry_after_s)),
            processed_at=None,
        )
