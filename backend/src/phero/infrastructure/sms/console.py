"""Console SMS adapter used in dev/demo/offline modes (FR-AUTH-05, FR-PAY-06)."""

from __future__ import annotations

from uuid import uuid4

import structlog

from phero.application.ports.sms import SmsMessage, SmsResult

logger = structlog.get_logger(__name__)


class ConsoleSmsSender:
    """Simulated SMS sender logging masked recipient metadata without exposing PII."""

    async def send(self, msg: SmsMessage) -> SmsResult:
        ref = f"SIM-SMS-{uuid4().hex[:8].upper()}"
        logger.info(
            "sms_simulated",
            provider="console",
            to_masked=msg.to.masked,
            idempotency_key=msg.idempotency_key,
            ref=ref,
        )
        return SmsResult(
            provider="console",
            sent=True,
            provider_ref=ref,
            simulated=True,
            error=None,
        )
