"""Twilio REST SMS adapter using httpx with 15 s timeout and masked logging (BE-10)."""

from __future__ import annotations

import httpx
import structlog

from phero.application.ports.sms import SmsMessage, SmsResult

logger = structlog.get_logger(__name__)


class TwilioSmsSender:
    """Async Twilio SMS adapter implementing SmsSender with idempotency deduplication."""

    def __init__(
        self,
        *,
        account_sid: str,
        auth_token: str,
        from_number: str,
        timeout_s: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._account_sid = account_sid
        self._auth_token = auth_token
        self._from_number = from_number
        self._timeout_s = timeout_s
        self._transport = transport
        self._sent_cache: dict[str, SmsResult] = {}

    async def send(self, msg: SmsMessage) -> SmsResult:
        existing = self._sent_cache.get(msg.idempotency_key)
        if existing is not None:
            return existing

        if not self._account_sid or not self._auth_token or not self._from_number:
            return SmsResult(
                provider="twilio",
                sent=False,
                provider_ref=None,
                simulated=False,
                error="Twilio credentials are not configured",
            )

        url = f"https://api.twilio.com/2010-04-01/Accounts/{self._account_sid}/Messages.json"
        try:
            async with httpx.AsyncClient(
                auth=(self._account_sid, self._auth_token),
                timeout=self._timeout_s,
                transport=self._transport,
            ) as client:
                resp = await client.post(
                    url,
                    data={
                        "To": msg.to.e164,
                        "From": self._from_number,
                        "Body": msg.body,
                    },
                )
                resp.raise_for_status()
                sid = str(resp.json().get("sid", ""))
                result = SmsResult(
                    provider="twilio",
                    sent=True,
                    provider_ref=sid or None,
                    simulated=False,
                    error=None,
                )
                self._sent_cache[msg.idempotency_key] = result
                logger.info(
                    "sms_sent",
                    provider="twilio",
                    to_masked=msg.to.masked,
                    idempotency_key=msg.idempotency_key,
                    ref=result.provider_ref,
                )
                return result
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning(
                "sms_send_failed",
                provider="twilio",
                to_masked=msg.to.masked,
                idempotency_key=msg.idempotency_key,
                error=str(exc),
            )
            return SmsResult(
                provider="twilio",
                sent=False,
                provider_ref=None,
                simulated=False,
                error=str(exc),
            )
