"""In-memory idempotent fake implementing PayoutProvider."""

from __future__ import annotations

from phero.application.ports.payout import PayoutRequest, PayoutResult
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
