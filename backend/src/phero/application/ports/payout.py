"""Payout provider and payout repository ports (buildplan §3.7, FR-PAY)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from phero.domain.values import PayoutProviderKind, PayoutStatus, Phone, RewardType, Taka


@dataclass(frozen=True, slots=True)
class PayoutRequest:
    """Idempotent payout command for an approved drop-off."""

    dropoff_id: UUID
    idempotency_key: str
    amount_bdt: Taka
    msisdn: Phone
    reward: RewardType


@dataclass(frozen=True, slots=True)
class PayoutResult:
    """Outcome returned by a payout provider adapter."""

    provider: PayoutProviderKind
    status: PayoutStatus
    amount_bdt: Taka
    provider_ref: str | None
    simulated: bool
    error: str | None = None


@dataclass(frozen=True, slots=True)
class PayoutRecord:
    """Persisted payout attempt record (unique per dropoff_id and idempotency_key)."""

    id: UUID
    dropoff_id: UUID
    provider: PayoutProviderKind
    idempotency_key: str
    amount_bdt: Taka
    msisdn_masked: str
    status: PayoutStatus
    provider_ref: str | None
    attempts: int
    last_error: str | None
    requested_at: datetime
    completed_at: datetime | None


class PayoutProvider(Protocol):
    """Port implemented by bKash sandbox, simulated, voucher, and fake adapters."""

    async def pay(self, req: PayoutRequest) -> PayoutResult: ...


class PayoutRepository(Protocol):
    """Port for persisting idempotent payout rows inside a Unit of Work."""

    async def get_by_dropoff_id(self, dropoff_id: UUID) -> PayoutRecord | None: ...

    async def get_by_idempotency_key(self, idempotency_key: str) -> PayoutRecord | None: ...

    async def upsert(self, record: PayoutRecord) -> PayoutRecord: ...
