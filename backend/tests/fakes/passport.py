"""In-memory fake implementing PassportQueryRepository over fake dropoff & shop repos."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from phero.application.ports.passport import PassportDailyRow, PassportShopRow
from phero.domain.values import DropoffStatus
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.network import FakeShopRepository

_DHAKA_TZ = timezone(timedelta(hours=6))
_KG_QUANT = Decimal("0.001")
_TAKA_QUANT = Decimal("0.01")
_VERIFIED_STATUSES = {DropoffStatus.APPROVED, DropoffStatus.PAID}


class FakePassportQueryRepository:
    """In-memory Picker Passport query fake mirroring SqlAlchemyPassportQueryRepository."""

    def __init__(
        self,
        *,
        dropoffs: FakeDropoffRepository,
        shops: FakeShopRepository,
    ) -> None:
        self._dropoffs = dropoffs
        self._shops = shops

    async def list_daily_totals(
        self,
        collector_id: UUID,
        *,
        since_utc: datetime,
    ) -> list[PassportDailyRow]:
        counts: dict[date, int] = {}
        kgs: dict[date, Decimal] = {}
        incomes: dict[date, Decimal] = {}
        for dropoff in self._dropoffs.list_all():
            if dropoff.collector_id != collector_id or dropoff.status not in _VERIFIED_STATUSES:
                continue
            ts = dropoff.decided_at or dropoff.received_at
            if ts < since_utc:
                continue
            day = ts.astimezone(_DHAKA_TZ).date()
            counts[day] = counts.get(day, 0) + 1
            kgs[day] = kgs.get(day, Decimal("0.000")) + dropoff.typed_kg.value
            payout = dropoff.payout_bdt.value if dropoff.payout_bdt is not None else Decimal("0.00")
            incomes[day] = incomes.get(day, Decimal("0.00")) + payout

        return [
            PassportDailyRow(
                day=day,
                dropoffs_count=counts[day],
                verified_kg=kgs[day].quantize(_KG_QUANT, rounding=ROUND_HALF_UP),
                income_bdt=incomes[day].quantize(_TAKA_QUANT, rounding=ROUND_HALF_UP),
            )
            for day in sorted(counts)
        ]

    async def list_shops_used(
        self,
        collector_id: UUID,
        *,
        since_utc: datetime,
    ) -> list[PassportShopRow]:
        counts: dict[UUID, int] = {}
        kgs: dict[UUID, Decimal] = {}
        for dropoff in self._dropoffs.list_all():
            if dropoff.collector_id != collector_id or dropoff.status not in _VERIFIED_STATUSES:
                continue
            ts = dropoff.decided_at or dropoff.received_at
            if ts < since_utc:
                continue
            counts[dropoff.shop_id] = counts.get(dropoff.shop_id, 0) + 1
            kgs[dropoff.shop_id] = (
                kgs.get(dropoff.shop_id, Decimal("0.000")) + dropoff.typed_kg.value
            )

        rows: list[PassportShopRow] = []
        for shop_id, kg in kgs.items():
            shop = await self._shops.get(shop_id)
            if shop is None:
                continue
            rows.append(
                PassportShopRow(
                    shop_id=shop.id,
                    shop_code=shop.code,
                    shop_name=shop.name,
                    thana=shop.thana,
                    dropoffs_count=counts[shop_id],
                    verified_kg=kg.quantize(_KG_QUANT, rounding=ROUND_HALF_UP),
                )
            )
        rows.sort(key=lambda r: (-r.verified_kg, r.shop_code))
        return rows

    async def get_first_verified_at(self, collector_id: UUID) -> datetime | None:
        timestamps = [
            dropoff.decided_at or dropoff.received_at
            for dropoff in self._dropoffs.list_all()
            if dropoff.collector_id == collector_id and dropoff.status in _VERIFIED_STATUSES
        ]
        return min(timestamps) if timestamps else None
