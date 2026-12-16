"""In-memory fakes for ShopRepository, CollectorRepository, and CompanyRepository."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from phero.application.ports.network import CollectorRecord, CompanyRecord, ShopRecord
from phero.domain.errors import ConflictError, NotFoundError
from phero.domain.values import CompanyKind, Kg, Phone, RewardType, ShopStatus, Taka
from tests.fakes.auth import (
    DEMO_ADMIN_USER_ID,
    DEMO_COMPANY_A_ID,
    DEMO_SHOP_ID,
    DEMO_SHOP_USER_ID,
)

DEMO_COLLECTOR_ID = UUID("00000000-0000-4000-8000-000000000217")
_SEED_TIME = datetime(2026, 12, 12, 6, 0, 0, tzinfo=UTC)


class FakeShopRepository:
    """In-memory partner shop repository."""

    def __init__(self) -> None:
        self._shops: dict[UUID, ShopRecord] = {}
        self._counter = 100

    @classmethod
    def with_demo_shop(cls) -> FakeShopRepository:
        repo = cls()
        repo._shops[DEMO_SHOP_ID] = ShopRecord(
            id=DEMO_SHOP_ID,
            code="S-014",
            owner_user_id=DEMO_SHOP_USER_ID,
            name="Jamal Store",
            owner_name="Md. Jamal Uddin",
            phone="+8801711000014",
            thana="Mirpur",
            address="Section 10, Road 4, Mirpur, Dhaka",
            lat=23.8069,
            lng=90.3687,
            status=ShopStatus.APPROVED,
            bin_capacity_kg=Kg(Decimal("50.000")),
            bin_current_kg=Kg(Decimal("31.400")),
            commission_bdt_per_kg=Taka(Decimal("3.00")),
            applied_at=_SEED_TIME,
            approved_at=_SEED_TIME,
            approved_by=DEMO_ADMIN_USER_ID,
        )
        return repo

    async def add(self, shop: ShopRecord) -> ShopRecord:
        self._shops[shop.id] = shop
        return shop

    async def get(self, shop_id: UUID) -> ShopRecord | None:
        return self._shops.get(shop_id)

    async def get_by_owner(self, owner_user_id: UUID) -> ShopRecord | None:
        for shop in self._shops.values():
            if shop.owner_user_id == owner_user_id:
                return shop
        return None

    async def list_by_status(
        self,
        *,
        status: ShopStatus | None = None,
        limit: int = 20,
    ) -> list[ShopRecord]:
        items = [shop for shop in self._shops.values() if status is None or shop.status == status]
        items.sort(key=lambda s: s.applied_at, reverse=True)
        return items[:limit]

    async def update_status(
        self,
        shop_id: UUID,
        *,
        status: ShopStatus,
        approved_at: datetime | None,
        approved_by: UUID | None,
    ) -> ShopRecord:
        shop = self._shops.get(shop_id)
        if shop is None:
            raise NotFoundError("Shop not found.")
        updated = replace(
            shop,
            status=status,
            approved_at=approved_at,
            approved_by=approved_by,
        )
        self._shops[shop_id] = updated
        return updated

    async def next_code(self) -> str:
        self._counter += 1
        return f"S-{self._counter:03d}"


class FakeCollectorRepository:
    """In-memory collector repository."""

    def __init__(self) -> None:
        self._collectors: dict[UUID, CollectorRecord] = {}
        self._counter = 1000

    @classmethod
    def with_demo_collector(cls) -> FakeCollectorRepository:
        repo = cls()
        repo._collectors[DEMO_COLLECTOR_ID] = CollectorRecord(
            id=DEMO_COLLECTOR_ID,
            code="P-0217",
            phone=Phone("01712-344521"),
            name="Rokeya",
            payout_msisdn=Phone("01712-344521"),
            reward_pref=RewardType.BKASH,
            registered_shop_id=DEMO_SHOP_ID,
            daily_cap_kg=Kg(Decimal("15.000")),
            consent_at=_SEED_TIME,
            created_at=_SEED_TIME,
        )
        return repo

    async def add(self, collector: CollectorRecord) -> CollectorRecord:
        if await self.find_by_phone(collector.phone) is not None:
            raise ConflictError("Collector already exists.", code="COLLECTOR_EXISTS")
        self._collectors[collector.id] = collector
        return collector

    async def find_by_phone(self, phone: Phone) -> CollectorRecord | None:
        for collector in self._collectors.values():
            if collector.phone == phone:
                return collector
        return None

    async def get(self, collector_id: UUID) -> CollectorRecord | None:
        return self._collectors.get(collector_id)

    async def list_recent(self, *, limit: int = 50) -> list[CollectorRecord]:
        items = sorted(self._collectors.values(), key=lambda c: c.created_at, reverse=True)
        return items[:limit]

    async def next_code(self) -> str:
        self._counter += 1
        return f"P-{self._counter:04d}"


class FakeCompanyRepository:
    """In-memory producer/brand/PRO company repository."""

    def __init__(self) -> None:
        self._companies: dict[UUID, CompanyRecord] = {}

    @classmethod
    def with_demo_company(cls) -> FakeCompanyRepository:
        repo = cls()
        repo._companies[DEMO_COMPANY_A_ID] = CompanyRecord(
            id=DEMO_COMPANY_A_ID,
            name="Dhaka Circular PRO (Demo)",
            kind=CompanyKind.PRO,
            created_at=_SEED_TIME,
        )
        return repo

    async def add_company(self, company: CompanyRecord) -> CompanyRecord:
        self._companies[company.id] = company
        return company

    async def get_company(self, company_id: UUID) -> CompanyRecord | None:
        return self._companies.get(company_id)
