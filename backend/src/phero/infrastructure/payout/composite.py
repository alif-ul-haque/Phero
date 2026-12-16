"""Strategy router dispatching discount rewards to voucher and bKash rewards to mobile money."""

from __future__ import annotations

from phero.application.ports.payout import PayoutProvider, PayoutRequest, PayoutResult
from phero.domain.values import RewardType


class CompositePayoutProvider:
    """Routes RewardType.DISCOUNT to VoucherPayoutProvider and BKASH to primary provider."""

    def __init__(
        self,
        *,
        mobile_money_provider: PayoutProvider,
        voucher_provider: PayoutProvider,
    ) -> None:
        self._mobile = mobile_money_provider
        self._voucher = voucher_provider

    async def pay(self, req: PayoutRequest) -> PayoutResult:
        if req.reward == RewardType.DISCOUNT:
            return await self._voucher.pay(req)
        return await self._mobile.pay(req)
