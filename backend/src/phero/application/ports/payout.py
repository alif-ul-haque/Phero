"""Payout provider port (buildplan §3.7, FR-PAY)."""

from __future__ import annotations

from dataclasses import dataclass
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


class PayoutProvider(Protocol):
    """Port implemented by bKash sandbox, simulated, voucher, and fake adapters."""

    async def pay(self, req: PayoutRequest) -> PayoutResult: ...
