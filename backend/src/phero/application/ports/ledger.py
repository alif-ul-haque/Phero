"""Append-only hash-chained ledger repository port (buildplan §3.7, FR-LED)."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from phero.domain.model.ledger import LedgerEntry, LedgerEvent, VerifyResult
from phero.domain.values import LedgerEventType


class LedgerRepository(Protocol):
    """Port for appending and verifying hash-chained ledger entries inside a Unit of Work."""

    async def append(self, event: LedgerEvent) -> LedgerEntry: ...

    async def has_event(self, entity_id: UUID, event_type: LedgerEventType) -> bool: ...

    async def list_entries(self, *, from_seq: int = 1, limit: int = 50) -> list[LedgerEntry]: ...

    async def verify(self, from_seq: int = 1, to_seq: int | None = None) -> VerifyResult: ...
