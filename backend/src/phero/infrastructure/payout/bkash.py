"""bKash sandbox REST disbursement adapter using httpx with 15 s timeout (FR-PAY-01)."""

from __future__ import annotations

import httpx
import structlog

from phero.application.ports.payout import PayoutRequest, PayoutResult
from phero.domain.values import PayoutProviderKind, PayoutStatus

logger = structlog.get_logger(__name__)


class BkashSandboxPayoutProvider:
    """Async bKash sandbox adapter mapping HTTP/network failures cleanly to PayoutStatus.FAILED."""

    def __init__(
        self,
        *,
        base_url: str,
        app_key: str,
        app_secret: str,
        username: str,
        password: str,
        timeout_s: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._app_key = app_key
        self._app_secret = app_secret
        self._username = username
        self._password = password
        self._timeout_s = timeout_s
        self._transport = transport

    async def pay(self, req: PayoutRequest) -> PayoutResult:
        if not self._base_url or not self._app_key:
            return PayoutResult(
                provider=PayoutProviderKind.BKASH_SANDBOX,
                status=PayoutStatus.FAILED,
                amount_bdt=req.amount_bdt,
                provider_ref=None,
                simulated=False,
                error="bKash sandbox credentials are not configured",
            )

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=self._timeout_s,
                transport=self._transport,
            ) as client:
                token_resp = await client.post(
                    "/tokenized/checkout/token/grant",
                    headers={"username": self._username, "password": self._password},
                    json={"app_key": self._app_key, "app_secret": self._app_secret},
                )
                token_resp.raise_for_status()
                id_token = str(token_resp.json()["id_token"])

                disburse_resp = await client.post(
                    "/tokenized/checkout/b2cPayment",
                    headers={
                        "Authorization": id_token,
                        "X-APP-Key": self._app_key,
                        "Idempotency-Key": req.idempotency_key,
                    },
                    json={
                        "amount": str(req.amount_bdt),
                        "currency": "BDT",
                        "merchantInvoiceNumber": req.idempotency_key,
                        "receiverMSISDN": req.msisdn.local,
                    },
                )
                disburse_resp.raise_for_status()
                data = disburse_resp.json()
                trx_id = data.get("trxID") or data.get("paymentID")
                if not trx_id:
                    return PayoutResult(
                        provider=PayoutProviderKind.BKASH_SANDBOX,
                        status=PayoutStatus.FAILED,
                        amount_bdt=req.amount_bdt,
                        provider_ref=None,
                        simulated=False,
                        error=str(data.get("statusMessage", "Missing trxID in bKash response")),
                    )
                return PayoutResult(
                    provider=PayoutProviderKind.BKASH_SANDBOX,
                    status=PayoutStatus.SENT,
                    amount_bdt=req.amount_bdt,
                    provider_ref=str(trx_id),
                    simulated=False,
                    error=None,
                )
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            logger.warning(
                "bkash_payout_failed",
                dropoff_id=str(req.dropoff_id),
                msisdn_masked=req.msisdn.masked,
                error=str(exc),
            )
            return PayoutResult(
                provider=PayoutProviderKind.BKASH_SANDBOX,
                status=PayoutStatus.FAILED,
                amount_bdt=req.amount_bdt,
                provider_ref=None,
                simulated=False,
                error=str(exc),
            )
