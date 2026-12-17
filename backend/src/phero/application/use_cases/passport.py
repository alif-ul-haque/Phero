"""Picker Passport use cases with 30/90-day windows and consent gate (BE-11, FR-PASS-01/02)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from phero.application.ports.network import CollectorRepository
from phero.application.ports.passport import (
    PassportDailyRow,
    PassportQueryRepository,
    PassportShopRow,
)
from phero.application.ports.uow import UnitOfWork
from phero.domain.errors import ForbiddenError, NotFoundError, ValidationError

_DHAKA_TZ = timezone(timedelta(hours=6))
_KG_QUANT = Decimal("0.001")
_TAKA_QUANT = Decimal("0.01")
_ALLOWED_WINDOWS = frozenset({30, 90})
_GENESIS_HASH = "0" * 64


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _window_start_utc(now_utc: datetime, days: int) -> datetime:
    now_dhaka = now_utc.astimezone(_DHAKA_TZ)
    midnight_dhaka = now_dhaka.replace(hour=0, minute=0, second=0, microsecond=0)
    start_dhaka = midnight_dhaka - timedelta(days=days - 1)
    return start_dhaka.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class PickerPassportResult:
    """Verified income & kg passport for a collector over the last 30 or 90 days."""

    collector_id: UUID
    collector_code: str
    collector_name: str
    msisdn_masked: str
    first_seen_at: datetime
    days: int
    can_share: bool
    consent_at: datetime | None
    total_dropoffs: int
    total_verified_kg: Decimal
    total_income_bdt: Decimal
    daily: list[PassportDailyRow]
    shops_used: list[PassportShopRow]
    generated_at: datetime


@dataclass(frozen=True, slots=True)
class ShareablePickerPassportResult:
    """Consent-gated external passport carrying live ledger verification stamp (FR-PASS-02)."""

    passport: PickerPassportResult
    ledger_ok: bool
    latest_seq: int
    latest_hash: str


class GetPickerPassport:
    """Return a collector's verified daily kg, income, shops used, and first-seen date."""

    def __init__(
        self,
        *,
        collector_repo: CollectorRepository,
        passport_query_repo: PassportQueryRepository,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._collector_repo = collector_repo
        self._passport_repo = passport_query_repo
        self._clock = clock

    async def execute(self, *, collector_id: UUID, days: int = 30) -> PickerPassportResult:
        if days not in _ALLOWED_WINDOWS:
            raise ValidationError(
                "Passport window 'days' must be 30 or 90.",
                code="INVALID_PASSPORT_WINDOW",
            )
        collector = await self._collector_repo.get(collector_id)
        if collector is None:
            raise NotFoundError("Collector not found.")

        now = self._clock()
        since_utc = _window_start_utc(now, days)
        daily = await self._passport_repo.list_daily_totals(collector_id, since_utc=since_utc)
        shops_used = await self._passport_repo.list_shops_used(collector_id, since_utc=since_utc)
        first_verified = await self._passport_repo.get_first_verified_at(collector_id)

        first_seen_at = (
            min(collector.created_at, first_verified)
            if first_verified is not None
            else collector.created_at
        )
        total_dropoffs = sum(row.dropoffs_count for row in daily)
        total_kg = sum((row.verified_kg for row in daily), Decimal("0.000")).quantize(
            _KG_QUANT, rounding=ROUND_HALF_UP
        )
        total_income = sum((row.income_bdt for row in daily), Decimal("0.00")).quantize(
            _TAKA_QUANT, rounding=ROUND_HALF_UP
        )

        return PickerPassportResult(
            collector_id=collector.id,
            collector_code=collector.code,
            collector_name=collector.name,
            msisdn_masked=collector.payout_msisdn.masked,
            first_seen_at=first_seen_at,
            days=days,
            can_share=collector.consent_at is not None,
            consent_at=collector.consent_at,
            total_dropoffs=total_dropoffs,
            total_verified_kg=total_kg,
            total_income_bdt=total_income,
            daily=daily,
            shops_used=shops_used,
            generated_at=now,
        )


class GetShareablePickerPassport:
    """Return an externally shareable passport ONLY when collector consent is recorded."""

    def __init__(
        self,
        *,
        collector_repo: CollectorRepository,
        passport_query_repo: PassportQueryRepository,
        uow_factory: Callable[[], UnitOfWork],
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._passport_uc = GetPickerPassport(
            collector_repo=collector_repo,
            passport_query_repo=passport_query_repo,
            clock=clock,
        )
        self._uow_factory = uow_factory

    async def execute(self, *, collector_id: UUID, days: int = 30) -> ShareablePickerPassportResult:
        passport = await self._passport_uc.execute(collector_id=collector_id, days=days)
        if not passport.can_share:
            raise ForbiddenError(
                "Collector consent is required before sharing the Picker Passport.",
                code="CONSENT_REQUIRED",
                title="Collector consent required",
            )
        async with self._uow_factory() as uow:
            verification = await uow.ledger.verify()
        return ShareablePickerPassportResult(
            passport=passport,
            ledger_ok=verification.ok,
            latest_seq=verification.latest_seq or 0,
            latest_hash=verification.latest_hash or _GENESIS_HASH,
        )
