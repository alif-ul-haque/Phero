"""Shop-discount voucher payout adapter (FR-PAY-01)."""

from __future__ import annotations

import hashlib

from phero.application.ports.payout import PayoutRequest, PayoutResult
from phero.domain.values import PayoutProviderKind, PayoutStatus


class VoucherPayoutProvider:
    """Records an idempotent shop discount voucher when reward == discount (FR-PAY-01)."""

    def __init__(self) -> None:
        self._cache: dict[str, PayoutResult] = {}

    async def pay(self, req: PayoutRequest) -> PayoutResult:
        existing = self._cache.get(req.idempotency_key)
        if existing is not None:
            return existing

        short = hashlib.sha256(req.idempotency_key.encode("utf-8")).hexdigest()[:6].upper()
        result = PayoutResult(
            provider=PayoutProviderKind.VOUCHER,
            status=PayoutStatus.SENT,
            amount_bdt=req.amount_bdt,
            provider_ref=f"VCH-{short}",
            simulated=False,
            error=None,
        )
        self._cache[req.idempotency_key] = result
        return result
