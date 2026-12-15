"""SMS sender port (buildplan §3.7, FR-PAY-04)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from phero.domain.values import Phone


@dataclass(frozen=True, slots=True)
class SmsMessage:
    """Bangla or English SMS payload with an idempotency key to prevent duplicate sends."""

    to: Phone
    body: str
    idempotency_key: str


@dataclass(frozen=True, slots=True)
class SmsResult:
    """Outcome returned by an SMS adapter (Twilio, console, or fake)."""

    provider: str
    sent: bool
    provider_ref: str | None
    simulated: bool
    error: str | None = None


class SmsSender(Protocol):
    """Port implemented by Twilio, console, and fake SMS adapters."""

    async def send(self, msg: SmsMessage) -> SmsResult: ...
