"""SQLAlchemy 2.0 implementation of LedgerRepository with advisory-lock chaining (§6.4)."""

from __future__ import annotations

import copy
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from phero.domain.model.ledger import LedgerEntry, LedgerEvent, VerifyResult
from phero.domain.services.ledger_chain import (
    GENESIS_PREV_HASH,
    compute_entry_hash,
    compute_payload_sha256,
    sealed_payload,
    verify_chain,
)
from phero.domain.values import LedgerEventType
from phero.infrastructure.db.orm import LedgerEntryOrm

_LEDGER_LOCK_SQL = text("SELECT pg_advisory_xact_lock(hashtext('phero_ledger'))")


def _to_entry(row: LedgerEntryOrm) -> LedgerEntry:
    return LedgerEntry(
        seq=row.seq,
        event_type=LedgerEventType(row.event_type),
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        payload=copy.deepcopy(row.payload),
        payload_sha256=row.payload_sha256,
        image_sha256=tuple(row.image_sha256),
        prev_hash=row.prev_hash,
        hash=row.hash,
        created_at=row.created_at,
    )


class SqlAlchemyLedgerRepository:
    """Append-only hash-chained ledger repository using a Postgres transaction advisory lock."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def append(self, event: LedgerEvent) -> LedgerEntry:
        await self._session.execute(_LEDGER_LOCK_SQL)
        head_stmt = select(LedgerEntryOrm.hash).order_by(LedgerEntryOrm.seq.desc()).limit(1)
        prev_hash = (await self._session.execute(head_stmt)).scalar_one_or_none()
        resolved_prev = prev_hash if prev_hash is not None else GENESIS_PREV_HASH

        now = datetime.now(UTC)
        payload = sealed_payload(event, now)
        sorted_images = sorted(event.image_sha256)
        payload_sha256 = compute_payload_sha256(payload)
        entry_hash = compute_entry_hash(
            prev_hash=resolved_prev,
            event_type=event.event_type,
            payload=payload,
            image_sha256=sorted_images,
        )

        row = LedgerEntryOrm(
            event_type=event.event_type.value,
            entity_type=event.entity_type,
            entity_id=event.entity_id,
            payload=payload,
            payload_sha256=payload_sha256,
            image_sha256=sorted_images,
            prev_hash=resolved_prev,
            hash=entry_hash,
            created_at=now,
        )
        self._session.add(row)
        await self._session.flush()
        return _to_entry(row)

    async def has_event(self, entity_id: UUID, event_type: LedgerEventType) -> bool:
        """Return whether this event is already recorded, so a repeated step can skip it."""
        stmt = (
            select(LedgerEntryOrm.seq)
            .where(
                LedgerEntryOrm.entity_id == entity_id,
                LedgerEntryOrm.event_type == event_type.value,
            )
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none() is not None

    async def list_entries(self, *, from_seq: int = 1, limit: int = 50) -> list[LedgerEntry]:
        stmt = (
            select(LedgerEntryOrm)
            .where(LedgerEntryOrm.seq >= from_seq)
            .order_by(LedgerEntryOrm.seq.asc())
            .limit(limit)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_entry(row) for row in rows]

    async def verify(self, from_seq: int = 1, to_seq: int | None = None) -> VerifyResult:
        stmt = select(LedgerEntryOrm).where(LedgerEntryOrm.seq >= from_seq)
        if to_seq is not None:
            stmt = stmt.where(LedgerEntryOrm.seq <= to_seq)
        stmt = stmt.order_by(LedgerEntryOrm.seq.asc())
        rows = (await self._session.execute(stmt)).scalars().all()
        if not rows:
            return VerifyResult(
                ok=True,
                checked=0,
                first_broken_seq=None,
                latest_seq=None,
                latest_hash=None,
            )

        entries = [_to_entry(row) for row in rows]
        first_seq = entries[0].seq
        if first_seq == 1:
            expected_prev = GENESIS_PREV_HASH
        else:
            prev_stmt = select(LedgerEntryOrm.hash).where(LedgerEntryOrm.seq == first_seq - 1)
            prev_hash = (await self._session.execute(prev_stmt)).scalar_one_or_none()
            if prev_hash is None:
                return VerifyResult(
                    ok=False,
                    checked=1,
                    first_broken_seq=first_seq,
                    latest_seq=entries[-1].seq,
                    latest_hash=entries[-1].hash,
                )
            expected_prev = prev_hash

        return verify_chain(entries, expected_prev_hash=expected_prev)
