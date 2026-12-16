"""SQLAlchemy 2.0 implementation of PayoutRepository."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from phero.application.ports.payout import PayoutRecord
from phero.domain.values import PayoutProviderKind, PayoutStatus, Taka
from phero.infrastructure.db.orm import PayoutOrm


def _to_record(row: PayoutOrm) -> PayoutRecord:
    return PayoutRecord(
        id=row.id,
        dropoff_id=row.dropoff_id,
        provider=PayoutProviderKind(row.provider),
        idempotency_key=row.idempotency_key,
        amount_bdt=Taka(row.amount_bdt),
        msisdn_masked=row.msisdn_masked,
        status=PayoutStatus(row.status),
        provider_ref=row.provider_ref,
        attempts=row.attempts,
        last_error=row.last_error,
        requested_at=row.requested_at,
        completed_at=row.completed_at,
    )


class SqlAlchemyPayoutRepository:
    """PostgreSQL payout repository backed by an AsyncSession inside a Unit of Work."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_dropoff_id(self, dropoff_id: UUID) -> PayoutRecord | None:
        stmt = select(PayoutOrm).where(PayoutOrm.dropoff_id == dropoff_id)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_record(row) if row is not None else None

    async def get_by_idempotency_key(self, idempotency_key: str) -> PayoutRecord | None:
        stmt = select(PayoutOrm).where(PayoutOrm.idempotency_key == idempotency_key)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_record(row) if row is not None else None

    async def upsert(self, record: PayoutRecord) -> PayoutRecord:
        existing = (
            await self._session.execute(
                select(PayoutOrm).where(PayoutOrm.dropoff_id == record.dropoff_id)
            )
        ).scalar_one_or_none()
        if existing is None:
            row = PayoutOrm(
                id=record.id,
                dropoff_id=record.dropoff_id,
                provider=record.provider.value,
                idempotency_key=record.idempotency_key,
                amount_bdt=record.amount_bdt.value,
                msisdn_masked=record.msisdn_masked,
                status=record.status.value,
                provider_ref=record.provider_ref,
                attempts=record.attempts,
                last_error=record.last_error,
                requested_at=record.requested_at,
                completed_at=record.completed_at,
            )
            self._session.add(row)
            await self._session.flush()
            return _to_record(row)

        existing.provider = record.provider.value
        existing.amount_bdt = record.amount_bdt.value
        existing.status = record.status.value
        existing.provider_ref = record.provider_ref
        existing.attempts = record.attempts
        existing.last_error = record.last_error
        existing.completed_at = record.completed_at
        await self._session.flush()
        return _to_record(existing)
