"""Idempotent payout execution use case with retry scheduling (BE-09, FR-PAY, AT-07/08)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from phero.application.ports.network import CollectorRepository
from phero.application.ports.payout import PayoutProvider, PayoutRecord, PayoutRequest
from phero.application.ports.uow import UnitOfWork
from phero.domain.errors import ConflictError, NotFoundError
from phero.domain.model.ledger import LedgerEvent
from phero.domain.services.payout_calc import (
    calculate_collector_payout,
    calculate_shop_commission,
)
from phero.domain.values import (
    DropoffStatus,
    LedgerEventType,
    OutboxTopic,
    PayoutStatus,
)

MAX_PAYOUT_ATTEMPTS = 3


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ExecutePayout:
    """Pay an approved drop-off at most once, logging PAYOUT_SENT and queueing SMS or retry."""

    def __init__(
        self,
        *,
        uow_factory: Callable[[], UnitOfWork],
        collector_repo: CollectorRepository,
        payout_provider: PayoutProvider,
        payout_tk_per_kg: Decimal,
        commission_tk_per_kg: Decimal,
        retry_backoff_base_s: int = 30,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._uow_factory = uow_factory
        self._collector_repo = collector_repo
        self._payout_provider = payout_provider
        self._payout_tk_per_kg = payout_tk_per_kg
        self._commission_tk_per_kg = commission_tk_per_kg
        self._retry_backoff_base_s = retry_backoff_base_s
        self._clock = clock

    async def execute(self, dropoff_id: UUID) -> PayoutRecord:
        idempotency_key = f"payout:{dropoff_id}"

        async with self._uow_factory() as uow:
            dropoff = await uow.dropoffs.get(dropoff_id)
            if dropoff is None:
                raise NotFoundError("Drop-off not found.")

            existing = await uow.payouts.get_by_dropoff_id(dropoff_id)
            if existing is not None and existing.status == PayoutStatus.SENT:
                return existing

            if dropoff.status not in (DropoffStatus.APPROVED, DropoffStatus.PAYOUT_FAILED):
                raise ConflictError(
                    f"Drop-off {dropoff.code} is '{dropoff.status.value}' and cannot be paid.",
                    code="DROPOFF_NOT_PAYABLE",
                    title="Drop-off not payable",
                )

            prior_attempts = existing.attempts if existing is not None else 0
            if prior_attempts >= MAX_PAYOUT_ATTEMPTS:
                raise ConflictError(
                    f"Drop-off {dropoff.code} has reached the maximum {MAX_PAYOUT_ATTEMPTS} "
                    "payout attempts.",
                    code="PAYOUT_ATTEMPTS_EXHAUSTED",
                    title="Payout retries exhausted",
                )

        collector = await self._collector_repo.get(dropoff.collector_id)
        if collector is None:
            raise NotFoundError("Collector not found.")

        amount_bdt = calculate_collector_payout(dropoff.typed_kg, tk_per_kg=self._payout_tk_per_kg)
        commission_bdt = calculate_shop_commission(
            dropoff.typed_kg, commission_per_kg=self._commission_tk_per_kg
        )

        # External provider call happens outside the DB transaction lock (idempotency_key safe).
        result = await self._payout_provider.pay(
            PayoutRequest(
                dropoff_id=dropoff.id,
                idempotency_key=idempotency_key,
                amount_bdt=amount_bdt,
                msisdn=collector.payout_msisdn,
                reward=dropoff.reward,
            )
        )

        now = self._clock()
        attempt_num = prior_attempts + 1
        payout_id = existing.id if existing is not None else uuid4()
        requested_at = existing.requested_at if existing is not None else now

        record = PayoutRecord(
            id=payout_id,
            dropoff_id=dropoff.id,
            provider=result.provider,
            idempotency_key=idempotency_key,
            amount_bdt=amount_bdt,
            msisdn_masked=collector.payout_msisdn.masked,
            status=result.status,
            provider_ref=result.provider_ref,
            attempts=attempt_num,
            last_error=result.error,
            requested_at=requested_at,
            completed_at=now if result.status == PayoutStatus.SENT else None,
        )

        async with self._uow_factory() as uow:
            # Double-check inside the transaction so concurrent workers never double-ledger/SMS.
            rechecked = await uow.payouts.get_by_dropoff_id(dropoff.id)
            if rechecked is not None and rechecked.status == PayoutStatus.SENT:
                return rechecked

            saved = await uow.payouts.upsert(record)
            if result.status == PayoutStatus.SENT:
                await uow.dropoffs.update_decision(
                    dropoff.id,
                    status=DropoffStatus.PAID,
                    reasons=dropoff.reasons,
                    decided_at=dropoff.decided_at or now,
                    payout_bdt=amount_bdt,
                    commission_bdt=commission_bdt,
                )
                await uow.ledger.append(
                    LedgerEvent(
                        event_type=LedgerEventType.PAYOUT_SENT,
                        entity_type="dropoff",
                        entity_id=dropoff.id,
                        payload={
                            "dropoff_code": dropoff.code,
                            "amount_bdt": str(amount_bdt),
                            "commission_bdt": str(commission_bdt),
                            "provider": result.provider.value,
                            "provider_ref": result.provider_ref,
                            "msisdn_masked": collector.payout_msisdn.masked,
                            "simulated": result.simulated,
                        },
                    )
                )
                await uow.outbox.enqueue(
                    OutboxTopic.SMS_SEND,
                    {
                        "idempotency_key": f"sms:payout:{dropoff.id}",
                        "dropoff_id": str(dropoff.id),
                        "dropoff_code": dropoff.code,
                        "collector_id": str(collector.id),
                        "typed_kg": str(dropoff.typed_kg),
                        "amount_bdt": str(amount_bdt),
                        "provider": result.provider.value,
                        "simulated": result.simulated,
                    },
                )
            else:
                await uow.dropoffs.update_decision(
                    dropoff.id,
                    status=DropoffStatus.PAYOUT_FAILED,
                    reasons=dropoff.reasons,
                    decided_at=dropoff.decided_at or now,
                )
                if attempt_num < MAX_PAYOUT_ATTEMPTS:
                    backoff_s = self._retry_backoff_base_s * (2 ** (attempt_num - 1))
                    await uow.outbox.enqueue(
                        OutboxTopic.PAYOUT_RETRY,
                        {
                            "dropoff_id": str(dropoff.id),
                            "attempt": attempt_num,
                            "retry_after_s": backoff_s,
                        },
                        delay_s=backoff_s,
                    )
            await uow.commit()
            return saved
