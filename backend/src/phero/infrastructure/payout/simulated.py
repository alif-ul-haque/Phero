"""Simulated payout adapter for dev, offline demo, and bKash fallback (FR-PAY-06)."""

from __future__ import annotations

import hashlib

from phero.application.ports.payout import PayoutRequest, PayoutResult
from phero.domain.values import PayoutProviderKind, PayoutStatus


class SimulatedPayoutProvider:
    """Idempotent simulated payout provider clearly flagged simulated=True (FR-PAY-06)."""

    def __init__(self) -> None:
        self._cache: dict[str, PayoutResult] = {}

    async def pay(self, req: PayoutRequest) -> PayoutResult:
        existing = self._cache.get(req.idempotency_key)
        if existing is not None:
            return existing

        short = hashlib.sha256(req.idempotency_key.encode("utf-8")).hexdigest()[:6].upper()
        result = PayoutResult(
            provider=PayoutProviderKind.SIMULATED,
            status=PayoutStatus.SENT,
            amount_bdt=req.amount_bdt,
            provider_ref=f"SIM-{short}",
            simulated=True,
            error=None,
        )
        self._cache[req.idempotency_key] = result
        return result
