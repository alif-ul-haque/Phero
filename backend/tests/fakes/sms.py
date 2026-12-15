"""In-memory idempotent fake implementing SmsSender."""

from __future__ import annotations

from phero.application.ports.sms import SmsMessage, SmsResult


class FakeSmsSender:
    """Fake SMS adapter recording sent messages and deduplicating by idempotency key."""

    def __init__(self, *, fail_next_n: int = 0) -> None:
        self.fail_next_n = fail_next_n
        self.sent_messages: list[SmsMessage] = []
        self._sent_by_key: dict[str, SmsResult] = {}
        self._counter = 0

    async def send(self, msg: SmsMessage) -> SmsResult:
        existing = self._sent_by_key.get(msg.idempotency_key)
        if existing is not None:
            return existing

        if self.fail_next_n > 0:
            self.fail_next_n -= 1
            return SmsResult(
                provider="fake_console",
                sent=False,
                provider_ref=None,
                simulated=True,
                error="Simulated SMS gateway timeout",
            )

        self._counter += 1
        self.sent_messages.append(msg)
        result = SmsResult(
            provider="fake_console",
            sent=True,
            provider_ref=f"FAKE-SMS-{self._counter:06d}",
            simulated=True,
            error=None,
        )
        self._sent_by_key[msg.idempotency_key] = result
        return result
