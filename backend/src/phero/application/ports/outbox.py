"""Transactional outbox repository port for SMS and payout retries (buildplan §6.3)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from phero.domain.values import OutboxStatus, OutboxTopic


@dataclass(frozen=True, slots=True)
class OutboxMessage:
    """Outbox row written inside the business transaction and drained by the worker."""

    id: UUID
    topic: OutboxTopic
    payload: dict[str, Any]
    status: OutboxStatus
    attempts: int
    available_at: datetime
    processed_at: datetime | None = None


class OutboxRepository(Protocol):
    """Port for transactional outbox persistence."""

    async def enqueue(self, topic: OutboxTopic, payload: dict[str, Any]) -> OutboxMessage: ...

    async def claim_batch(self, limit: int = 10) -> list[OutboxMessage]: ...

    async def mark_done(self, message_id: UUID) -> None: ...

    async def mark_failed(self, message_id: UUID, *, retry_after_s: int) -> None: ...
