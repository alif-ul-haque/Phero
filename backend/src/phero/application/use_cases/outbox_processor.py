"""Transactional outbox batch processor for sms.send and payout.retry (BE-10, FR-PAY-04/05)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from phero.application.ports.network import CollectorRepository
from phero.application.ports.outbox import OutboxMessage
from phero.application.ports.sms import SmsMessage, SmsSender
from phero.application.ports.uow import UnitOfWork
from phero.application.use_cases.payouts import ExecutePayout
from phero.domain.errors import ConflictError, NotFoundError
from phero.domain.services.sms_templates import (
    render_held_sms,
    render_payout_sms,
    render_rejected_sms,
)
from phero.domain.values import OutboxTopic

MAX_OUTBOX_ATTEMPTS = 5


@dataclass(frozen=True, slots=True)
class OutboxBatchResult:
    """Summary counters for one outbox worker polling tick."""

    claimed: int
    succeeded: int
    retried: int
    failed: int


class ProcessOutboxBatch:
    """Claim and dispatch pending outbox jobs without duplicating SMS or payouts."""

    def __init__(
        self,
        *,
        uow_factory: Callable[[], UnitOfWork],
        collector_repo: CollectorRepository,
        sms_sender: SmsSender,
        execute_payout: ExecutePayout,
        retry_backoff_base_s: int = 30,
    ) -> None:
        self._uow_factory = uow_factory
        self._collector_repo = collector_repo
        self._sms_sender = sms_sender
        self._execute_payout = execute_payout
        self._retry_backoff_base_s = retry_backoff_base_s

    async def execute(self, *, limit: int = 20) -> OutboxBatchResult:
        async with self._uow_factory() as uow:
            messages = await uow.outbox.claim_batch(limit=limit)
            await uow.commit()

        succeeded = 0
        retried = 0
        failed = 0

        for msg in messages:
            try:
                if msg.topic == OutboxTopic.SMS_SEND:
                    outcome = await self._handle_sms(msg)
                elif msg.topic == OutboxTopic.PAYOUT_RETRY:
                    outcome = await self._handle_payout_retry(msg)
                else:  # pragma: no cover - exhaustive over OutboxTopic
                    outcome = "done"
            except Exception:
                outcome = "retry"

            async with self._uow_factory() as uow:
                if outcome == "done":
                    await uow.outbox.mark_done(msg.id)
                    succeeded += 1
                elif msg.attempts < MAX_OUTBOX_ATTEMPTS:
                    delay_s = self._retry_backoff_base_s * (2 ** max(0, msg.attempts - 1))
                    await uow.outbox.mark_failed(msg.id, retry_after_s=delay_s)
                    retried += 1
                else:
                    await uow.outbox.mark_done(msg.id)
                    failed += 1
                await uow.commit()

        return OutboxBatchResult(
            claimed=len(messages),
            succeeded=succeeded,
            retried=retried,
            failed=failed,
        )

    async def _handle_sms(self, msg: OutboxMessage) -> str:
        payload = msg.payload
        raw_collector_id = payload.get("collector_id")
        if not raw_collector_id:
            return "done"

        collector = await self._collector_repo.get(UUID(str(raw_collector_id)))
        if collector is None:
            return "done"

        kind = str(payload.get("kind", "payout"))
        dropoff_code = str(payload.get("dropoff_code", ""))
        if kind == "held":
            body = render_held_sms(dropoff_code=dropoff_code)
        elif kind == "rejected":
            body = render_rejected_sms(dropoff_code=dropoff_code)
        else:
            month_raw = payload.get("month_income_bdt")
            body = render_payout_sms(
                dropoff_code=dropoff_code,
                typed_kg=Decimal(str(payload["typed_kg"])),
                amount_bdt=Decimal(str(payload["amount_bdt"])),
                month_income_bdt=Decimal(str(month_raw)) if month_raw is not None else None,
                simulated=bool(payload.get("simulated", False)),
            )

        idempotency_key = str(payload.get("idempotency_key") or f"sms:{msg.id}")
        result = await self._sms_sender.send(
            SmsMessage(
                to=collector.phone,
                body=body,
                idempotency_key=idempotency_key,
            )
        )
        return "done" if result.sent else "retry"

    async def _handle_payout_retry(self, msg: OutboxMessage) -> str:
        raw_dropoff_id = msg.payload.get("dropoff_id")
        if not raw_dropoff_id:
            return "done"
        try:
            await self._execute_payout.execute(UUID(str(raw_dropoff_id)))
        except (ConflictError, NotFoundError):
            # Already paid, non-payable, or attempts exhausted — retire this retry job.
            return "done"
        except Exception:
            # Transient network/provider failure (e.g. ConnectionError) -> retry with backoff.
            return "retry"
        return "done"
