"""In-memory idempotent fake implementing PayoutProvider."""

from __future__ import annotations

import copy
from uuid import UUID

from phero.application.ports.payout import PayoutRecord, PayoutRequest, PayoutResult
from phero.domain.values import PayoutProviderKind, PayoutStatus, RewardType


class FakePayoutProvider:
    """Fake payout adapter supporting idempotency and configurable transient failures."""

    def __init__(self, *, fail_next_n: int = 0) -> None:
        self.fail_next_n = fail_next_n
        self.calls: list[PayoutRequest] = []
        self._sent_by_key: dict[str, PayoutResult] = {}
        self._counter = 0

    @property
    def paid_count(self) -> int:
        """Number of unique successful payouts executed."""
        return len(self._sent_by_key)

    async def pay(self, req: PayoutRequest) -> PayoutResult:
        self.calls.append(req)
        existing = self._sent_by_key.get(req.idempotency_key)
        if existing is not None:
            return existing

        provider = (
            PayoutProviderKind.VOUCHER
            if req.reward == RewardType.DISCOUNT
            else PayoutProviderKind.SIMULATED
        )
        if self.fail_next_n > 0:
            self.fail_next_n -= 1
            return PayoutResult(
                provider=provider,
                status=PayoutStatus.FAILED,
                amount_bdt=req.amount_bdt,
                provider_ref=None,
                simulated=True,
                error="Simulated transient provider error",
            )

        self._counter += 1
        result = PayoutResult(
            provider=provider,
            status=PayoutStatus.SENT,
            amount_bdt=req.amount_bdt,
            provider_ref=f"FAKE-PAY-{self._counter:06d}",
            simulated=True,
            error=None,
        )
        self._sent_by_key[req.idempotency_key] = result
        return result


class FakePayoutRepository:
    """In-memory PayoutRepository supporting UoW snapshot and rollback."""

    def __init__(self) -> None:
        self._by_dropoff: dict[UUID, PayoutRecord] = {}

    def snapshot(self) -> dict[UUID, PayoutRecord]:
        return copy.deepcopy(self._by_dropoff)

    def restore(self, snapshot: dict[UUID, PayoutRecord]) -> None:
        self._by_dropoff = snapshot

    async def get_by_dropoff_id(self, dropoff_id: UUID) -> PayoutRecord | None:
        return self._by_dropoff.get(dropoff_id)

    async def get_by_idempotency_key(self, idempotency_key: str) -> PayoutRecord | None:
        for record in self._by_dropoff.values():
            if record.idempotency_key == idempotency_key:
                return record
        return None

    async def upsert(self, record: PayoutRecord) -> PayoutRecord:
        self._by_dropoff[record.dropoff_id] = record
        return record
