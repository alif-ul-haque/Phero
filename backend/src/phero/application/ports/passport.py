"""Read-query port for Picker Passport daily verified kg/income and shops used (BE-11)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PassportDailyRow:
    """One Asia/Dhaka calendar day of verified drop-offs for a collector (FR-PASS-01)."""

    day: date
    dropoffs_count: int
    verified_kg: Decimal
    income_bdt: Decimal


@dataclass(frozen=True, slots=True)
class PassportShopRow:
    """Partner shop visited by a collector within the passport window."""

    shop_id: UUID
    shop_code: str
    shop_name: str
    thana: str
    dropoffs_count: int
    verified_kg: Decimal


class PassportQueryRepository(Protocol):
    """Read-only queries backing Picker Passport (FR-PASS-01/02)."""

    async def list_daily_totals(
        self,
        collector_id: UUID,
        *,
        since_utc: datetime,
    ) -> list[PassportDailyRow]: ...

    async def list_shops_used(
        self,
        collector_id: UUID,
        *,
        since_utc: datetime,
    ) -> list[PassportShopRow]: ...

    async def get_first_verified_at(self, collector_id: UUID) -> datetime | None: ...
