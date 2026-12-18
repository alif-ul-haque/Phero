"""In-memory fake implementing LedgerRepository with real SHA-256 hash chaining."""

from __future__ import annotations

import copy
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from phero.domain.model.ledger import LedgerEntry, LedgerEvent, VerifyResult
from phero.domain.services.ledger_chain import (
    GENESIS_PREV_HASH,
    compute_entry_hash,
    compute_payload_sha256,
    sealed_payload,
    verify_chain,
)
from phero.domain.values import LedgerEventType


class FakeLedgerRepository:
    """In-memory hash-chained ledger supporting UoW rollback and tamper simulation."""

    def __init__(self) -> None:
        self._entries: list[LedgerEntry] = []

    def snapshot(self) -> list[LedgerEntry]:
        return copy.deepcopy(self._entries)

    def restore(self, snapshot: list[LedgerEntry]) -> None:
        self._entries = snapshot

    async def append(self, event: LedgerEvent) -> LedgerEntry:
        seq = len(self._entries) + 1
        prev_hash = self._entries[-1].hash if self._entries else GENESIS_PREV_HASH
        now = datetime.now(UTC)
        payload = sealed_payload(event, now)
        payload_sha256 = compute_payload_sha256(payload)
        entry_hash = compute_entry_hash(
            prev_hash=prev_hash,
            event_type=event.event_type,
            payload=payload,
            image_sha256=event.image_sha256,
        )
        entry = LedgerEntry(
            seq=seq,
            event_type=event.event_type,
            entity_type=event.entity_type,
            entity_id=event.entity_id,
            payload=payload,
            payload_sha256=payload_sha256,
            image_sha256=tuple(sorted(event.image_sha256)),
            prev_hash=prev_hash,
            hash=entry_hash,
            created_at=now,
        )
        self._entries.append(entry)
        return entry

    async def has_event(self, entity_id: UUID, event_type: LedgerEventType) -> bool:
        return any(e.entity_id == entity_id and e.event_type == event_type for e in self._entries)

    async def list_entries(self, *, from_seq: int = 1, limit: int = 50) -> list[LedgerEntry]:
        filtered = [entry for entry in self._entries if entry.seq >= from_seq]
        return filtered[:limit]

    async def verify(self, from_seq: int = 1, to_seq: int | None = None) -> VerifyResult:
        selected = [
            entry
            for entry in self._entries
            if entry.seq >= from_seq and (to_seq is None or entry.seq <= to_seq)
        ]
        if not selected:
            return VerifyResult(
                ok=True,
                checked=0,
                first_broken_seq=None,
                latest_seq=None,
                latest_hash=None,
            )
        expected_prev = (
            GENESIS_PREV_HASH if selected[0].seq == 1 else self._entries[selected[0].seq - 2].hash
        )
        return verify_chain(selected, expected_prev_hash=expected_prev)

    def tamper_payload(self, seq: int, new_payload: dict[str, Any]) -> None:
        """Test helper simulating an unauthorized out-of-band DB edit (AT-10)."""
        idx = seq - 1
        original = self._entries[idx]
        self._entries[idx] = LedgerEntry(
            seq=original.seq,
            event_type=original.event_type,
            entity_type=original.entity_type,
            entity_id=original.entity_id,
            payload=copy.deepcopy(new_payload),
            payload_sha256=original.payload_sha256,
            image_sha256=original.image_sha256,
            prev_hash=original.prev_hash,
            hash=original.hash,
            created_at=original.created_at,
        )
