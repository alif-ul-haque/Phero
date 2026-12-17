"""In-memory fake implementing BrandQueryRepository over fake company, shop, and dropoff repos."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from phero.application.ports.brand_queries import (
    BrandLedgerRefRow,
    CategoryCollectedRow,
    MonthlyTrendRow,
    ObligationRow,
    PartnerShopRow,
    SkuBreakdownRow,
    ThanaBreakdownRow,
)
from phero.application.ports.dropoff_queries import DropoffSummaryView
from phero.domain.values import DropoffStatus, EprCategory, PackType
from tests.fakes.auth import DEMO_COMPANY_A_ID, DEMO_COMPANY_B_ID
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.network import FakeCollectorRepository, FakeCompanyRepository, FakeShopRepository

_DHAKA_TZ = timezone(timedelta(hours=6))
_KG_QUANT = Decimal("0.001")
_VERIFIED_STATUSES = {DropoffStatus.APPROVED, DropoffStatus.PAID}

DEMO_BRAND_SUNSILK_ID = UUID("00000000-0000-4000-8000-000000000301")
DEMO_BRAND_PRAN_ID = UUID("00000000-0000-4000-8000-000000000302")
DEMO_BRAND_B_ID = UUID("00000000-0000-4000-8000-000000000399")

DEMO_SKU_SUNSILK_ID = UUID("00000000-0000-4000-8000-000000000401")
DEMO_SKU_PRAN_ID = UUID("00000000-0000-4000-8000-000000000402")
DEMO_SKU_B_ID = UUID("00000000-0000-4000-8000-000000000499")


@dataclass(frozen=True, slots=True)
class FakeBrand:
    id: UUID
    company_id: UUID
    key: str


@dataclass(frozen=True, slots=True)
class FakeSku:
    id: UUID
    brand_id: UUID
    name: str
    pack_type: PackType
    epr_category: EprCategory


def _q(val: Decimal) -> Decimal:
    return val.quantize(_KG_QUANT, rounding=ROUND_HALF_UP)


def _month_window_start_utc(now_utc: datetime, months: int) -> datetime:
    now_dhaka = now_utc.astimezone(_DHAKA_TZ)
    total_months = now_dhaka.year * 12 + (now_dhaka.month - 1) - max(0, months - 1)
    start_year, start_month_zero = divmod(total_months, 12)
    start_dhaka = datetime(start_year, start_month_zero + 1, 1, 0, 0, 0, tzinfo=_DHAKA_TZ)
    return start_dhaka.astimezone(UTC)


class FakeBrandQueryRepository:
    """In-memory EPR analytics query fake mirroring SqlAlchemyBrandQueryRepository."""

    def __init__(
        self,
        *,
        companies: FakeCompanyRepository,
        shops: FakeShopRepository,
        dropoffs: FakeDropoffRepository,
        ledger: FakeLedgerRepository | None = None,
        collectors: FakeCollectorRepository | None = None,
    ) -> None:
        self._companies = companies
        self._shops = shops
        self._dropoffs = dropoffs
        self._ledger = ledger
        self._collectors = collectors
        self._brands: dict[UUID, FakeBrand] = {}
        self._skus: dict[UUID, FakeSku] = {}
        self._obligations: dict[tuple[UUID, int], list[ObligationRow]] = {}

    @classmethod
    def with_demo_catalog(
        cls,
        *,
        companies: FakeCompanyRepository,
        shops: FakeShopRepository,
        dropoffs: FakeDropoffRepository,
        ledger: FakeLedgerRepository | None = None,
        collectors: FakeCollectorRepository | None = None,
    ) -> FakeBrandQueryRepository:
        repo = cls(
            companies=companies,
            shops=shops,
            dropoffs=dropoffs,
            ledger=ledger,
            collectors=collectors,
        )
        repo.add_brand(FakeBrand(DEMO_BRAND_SUNSILK_ID, DEMO_COMPANY_A_ID, "sunsilk"))
        repo.add_brand(FakeBrand(DEMO_BRAND_PRAN_ID, DEMO_COMPANY_A_ID, "pran"))
        repo.add_brand(FakeBrand(DEMO_BRAND_B_ID, DEMO_COMPANY_B_ID, "other_co"))

        repo.add_sku(
            FakeSku(
                id=DEMO_SKU_SUNSILK_ID,
                brand_id=DEMO_BRAND_SUNSILK_ID,
                name="Sunsilk Black Shine 6ml Sachet",
                pack_type=PackType.MULTILAYER,
                epr_category=EprCategory.FLEXIBLE,
            )
        )
        repo.add_sku(
            FakeSku(
                id=DEMO_SKU_PRAN_ID,
                brand_id=DEMO_BRAND_PRAN_ID,
                name="Pran 500ml PET Bottle",
                pack_type=PackType.PET,
                epr_category=EprCategory.RIGID,
            )
        )
        repo.add_sku(
            FakeSku(
                id=DEMO_SKU_B_ID,
                brand_id=DEMO_BRAND_B_ID,
                name="OtherCo Sachet",
                pack_type=PackType.MONO_FILM,
                epr_category=EprCategory.FLEXIBLE,
            )
        )
        repo.set_obligations(
            DEMO_COMPANY_A_ID,
            1,
            [
                ObligationRow(
                    EprCategory.RIGID, Decimal("10000.000"), Decimal("15.00"), Decimal("7.50")
                ),
                ObligationRow(
                    EprCategory.FLEXIBLE, Decimal("20000.000"), Decimal("15.00"), Decimal("7.50")
                ),
                ObligationRow(
                    EprCategory.EPS, Decimal("500.000"), Decimal("15.00"), Decimal("7.50")
                ),
                ObligationRow(
                    EprCategory.SINGLE_USE, Decimal("1000.000"), Decimal("15.00"), Decimal("7.50")
                ),
                ObligationRow(
                    EprCategory.OTHER, Decimal("500.000"), Decimal("15.00"), Decimal("7.50")
                ),
            ],
        )
        return repo

    def add_brand(self, brand: FakeBrand) -> None:
        self._brands[brand.id] = brand

    def add_sku(self, sku: FakeSku) -> None:
        self._skus[sku.id] = sku

    def set_obligations(
        self,
        company_id: UUID,
        epr_year: int,
        rows: list[ObligationRow],
    ) -> None:
        self._obligations[(company_id, epr_year)] = list(rows)

    def _company_brand_ids(self, company_id: UUID) -> set[UUID]:
        return {b.id for b in self._brands.values() if b.company_id == company_id}

    async def get_company_name(self, company_id: UUID) -> str | None:
        company = await self._companies.get_company(company_id)
        return company.name if company is not None else None

    async def list_obligations(self, company_id: UUID, epr_year: int) -> list[ObligationRow]:
        return list(self._obligations.get((company_id, epr_year), []))

    async def list_collected_by_category(self, company_id: UUID) -> list[CategoryCollectedRow]:
        brand_ids = self._company_brand_ids(company_id)
        totals: dict[EprCategory, Decimal] = {}
        for dropoff in self._dropoffs.list_all():
            if dropoff.status not in _VERIFIED_STATUSES:
                continue
            for share in self._dropoffs.get_shares(dropoff.id):
                if share.brand_id in brand_ids:
                    totals[share.epr_category] = (
                        totals.get(share.epr_category, Decimal("0.000")) + share.kg.value
                    )
        return [
            CategoryCollectedRow(category=cat, collected_kg=_q(total))
            for cat, total in totals.items()
        ]

    async def get_unattributed_kg(self) -> Decimal:
        total = Decimal("0.000")
        for dropoff in self._dropoffs.list_all():
            if dropoff.status not in _VERIFIED_STATUSES:
                continue
            for share in self._dropoffs.get_shares(dropoff.id):
                if share.brand_id is None:
                    total += share.kg.value
        return _q(total)

    async def list_thana_breakdown(self, company_id: UUID) -> list[ThanaBreakdownRow]:
        brand_ids = self._company_brand_ids(company_id)
        kg_by_thana: dict[str, Decimal] = {}
        dropoffs_by_thana: dict[str, set[UUID]] = {}
        for dropoff in self._dropoffs.list_all():
            if dropoff.status not in _VERIFIED_STATUSES:
                continue
            shop = await self._shops.get(dropoff.shop_id)
            if shop is None:
                continue
            for share in self._dropoffs.get_shares(dropoff.id):
                if share.brand_id in brand_ids:
                    kg_by_thana[shop.thana] = (
                        kg_by_thana.get(shop.thana, Decimal("0.000")) + share.kg.value
                    )
                    dropoffs_by_thana.setdefault(shop.thana, set()).add(dropoff.id)
        rows = [
            ThanaBreakdownRow(
                thana=thana,
                collected_kg=_q(total),
                dropoffs_count=len(dropoffs_by_thana[thana]),
            )
            for thana, total in kg_by_thana.items()
        ]
        rows.sort(key=lambda r: (-r.collected_kg, r.thana))
        return rows

    async def list_monthly_trend(
        self,
        company_id: UUID,
        *,
        months: int,
        now_utc: datetime,
    ) -> list[MonthlyTrendRow]:
        brand_ids = self._company_brand_ids(company_id)
        cutoff = _month_window_start_utc(now_utc, months)
        kg_by_month: dict[str, Decimal] = {}
        dropoffs_by_month: dict[str, set[UUID]] = {}
        for dropoff in self._dropoffs.list_all():
            if dropoff.status not in _VERIFIED_STATUSES:
                continue
            ts = dropoff.decided_at or dropoff.received_at
            if ts < cutoff:
                continue
            month_key = ts.astimezone(_DHAKA_TZ).strftime("%Y-%m")
            for share in self._dropoffs.get_shares(dropoff.id):
                if share.brand_id in brand_ids:
                    kg_by_month[month_key] = (
                        kg_by_month.get(month_key, Decimal("0.000")) + share.kg.value
                    )
                    dropoffs_by_month.setdefault(month_key, set()).add(dropoff.id)
        return [
            MonthlyTrendRow(
                month=month,
                collected_kg=_q(kg_by_month[month]),
                dropoffs_count=len(dropoffs_by_month[month]),
            )
            for month in sorted(kg_by_month)
        ]

    async def list_partner_shops(self, company_id: UUID) -> list[PartnerShopRow]:
        brand_ids = self._company_brand_ids(company_id)
        kg_by_shop: dict[UUID, Decimal] = {}
        dropoffs_by_shop: dict[UUID, set[UUID]] = {}
        for dropoff in self._dropoffs.list_all():
            if dropoff.status not in _VERIFIED_STATUSES:
                continue
            for share in self._dropoffs.get_shares(dropoff.id):
                if share.brand_id in brand_ids:
                    kg_by_shop[dropoff.shop_id] = (
                        kg_by_shop.get(dropoff.shop_id, Decimal("0.000")) + share.kg.value
                    )
                    dropoffs_by_shop.setdefault(dropoff.shop_id, set()).add(dropoff.id)
        rows: list[PartnerShopRow] = []
        for shop_id, total in kg_by_shop.items():
            shop = await self._shops.get(shop_id)
            if shop is None:
                continue
            rows.append(
                PartnerShopRow(
                    id=shop.id,
                    code=shop.code,
                    name=shop.name,
                    thana=shop.thana,
                    lat=shop.lat,
                    lng=shop.lng,
                    collected_kg=_q(total),
                    dropoffs_count=len(dropoffs_by_shop[shop_id]),
                )
            )
        rows.sort(key=lambda r: (-r.collected_kg, r.code))
        return rows

    async def list_sku_breakdown(self, company_id: UUID) -> list[SkuBreakdownRow]:
        brand_ids = self._company_brand_ids(company_id)
        items_by_sku: dict[UUID, int] = {}
        kg_by_sku: dict[UUID, Decimal] = {}
        for dropoff in self._dropoffs.list_all():
            if dropoff.status not in _VERIFIED_STATUSES:
                continue
            for share in self._dropoffs.get_shares(dropoff.id):
                if share.brand_id in brand_ids and share.sku_id is not None:
                    items_by_sku[share.sku_id] = items_by_sku.get(share.sku_id, 0) + share.items
                    kg_by_sku[share.sku_id] = (
                        kg_by_sku.get(share.sku_id, Decimal("0.000")) + share.kg.value
                    )
        rows: list[SkuBreakdownRow] = []
        for sku_id, total_kg in kg_by_sku.items():
            sku = self._skus.get(sku_id)
            if sku is None:
                continue
            brand = self._brands.get(sku.brand_id)
            if brand is None:
                continue
            rows.append(
                SkuBreakdownRow(
                    sku_id=sku.id,
                    brand=brand.key,
                    name=sku.name,
                    pack_type=sku.pack_type,
                    epr_category=sku.epr_category,
                    items=items_by_sku[sku_id],
                    kg=_q(total_kg),
                )
            )
        rows.sort(key=lambda r: (-r.kg, r.name))
        return rows

    async def list_ledger_refs(
        self,
        company_id: UUID,
        *,
        limit: int = 100,
    ) -> list[BrandLedgerRefRow]:
        if self._ledger is None:
            return []
        brand_ids = self._company_brand_ids(company_id)
        code_by_dropoff: dict[UUID, str] = {}
        for dropoff in self._dropoffs.list_all():
            if dropoff.status not in _VERIFIED_STATUSES:
                continue
            if any(s.brand_id in brand_ids for s in self._dropoffs.get_shares(dropoff.id)):
                code_by_dropoff[dropoff.id] = dropoff.code
        if not code_by_dropoff:
            return []

        entries = await self._ledger.list_entries(from_seq=1, limit=10_000)
        refs = [
            BrandLedgerRefRow(
                seq=entry.seq,
                event_type=entry.event_type.value,
                dropoff_id=entry.entity_id,
                dropoff_code=code_by_dropoff[entry.entity_id],
                hash=entry.hash,
                created_at=entry.created_at,
            )
            for entry in entries
            if entry.entity_type == "dropoff" and entry.entity_id in code_by_dropoff
        ]
        refs.sort(key=lambda r: r.seq, reverse=True)
        return refs[:limit]

    async def list_verified_batches(
        self,
        company_id: UUID,
        *,
        limit: int = 50,
    ) -> list[DropoffSummaryView]:
        brand_ids = self._company_brand_ids(company_id)
        matching = [
            d
            for d in self._dropoffs.list_all()
            if d.status in _VERIFIED_STATUSES
            and any(s.brand_id in brand_ids for s in self._dropoffs.get_shares(d.id))
        ]
        matching.sort(key=lambda d: d.received_at, reverse=True)
        batches: list[DropoffSummaryView] = []
        for dropoff in matching[:limit]:
            shop = await self._shops.get(dropoff.shop_id)
            if shop is None:
                continue
            collector = (
                await self._collectors.get(dropoff.collector_id)
                if self._collectors is not None
                else None
            )
            batches.append(
                DropoffSummaryView(
                    id=dropoff.id,
                    code=dropoff.code,
                    status=dropoff.status,
                    typed_kg=dropoff.typed_kg.value,
                    reward=dropoff.reward,
                    payout_bdt=(
                        dropoff.payout_bdt.value if dropoff.payout_bdt is not None else None
                    ),
                    commission_bdt=(
                        dropoff.commission_bdt.value if dropoff.commission_bdt is not None else None
                    ),
                    reasons=dropoff.reasons,
                    shop_id=shop.id,
                    shop_code=shop.code,
                    shop_name=shop.name,
                    collector_id=dropoff.collector_id,
                    collector_code=collector.code if collector is not None else "P-0000",
                    collector_name=collector.name if collector is not None else "Collector",
                    collector_msisdn_masked=(
                        collector.payout_msisdn.masked if collector is not None else "erased"
                    ),
                    received_at=dropoff.received_at,
                    decided_at=dropoff.decided_at,
                )
            )
        return batches

    async def is_verified_dropoff_for_company(
        self,
        company_id: UUID,
        dropoff_id: UUID,
    ) -> bool:
        dropoff = await self._dropoffs.get(dropoff_id)
        if dropoff is None or dropoff.status not in _VERIFIED_STATUSES:
            return False
        brand_ids = self._company_brand_ids(company_id)
        return any(s.brand_id in brand_ids for s in self._dropoffs.get_shares(dropoff_id))
