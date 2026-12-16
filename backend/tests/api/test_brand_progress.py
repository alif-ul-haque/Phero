"""API & unit tests for BE-12: Brand EPR progress, trend, shops, SKUs, and tenant isolation."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from phero.application.ports.brand_queries import BrandQueryRepository
from phero.application.ports.dropoffs import BrandShareRecord, DropoffRecord
from phero.application.ports.network import CompanyRecord, ShopRecord
from phero.config import Settings
from phero.container import Container
from phero.domain.values import (
    CompanyKind,
    DropoffStatus,
    EprCategory,
    Kg,
    RewardType,
    ShopStatus,
    Taka,
)
from phero.infrastructure.auth import PyJwtTokenService
from phero.infrastructure.db.repositories.brand_queries import SqlAlchemyBrandQueryRepository
from phero.presentation.main import create_app
from tests.fakes.auth import (
    DEMO_ADMIN_USER_ID,
    DEMO_COMPANY_A_ID,
    DEMO_COMPANY_B_ID,
    DEMO_OTHER_SHOP_ID,
    DEMO_SHOP_ID,
    FakeAuthRepository,
    FakePasswordHasher,
)
from tests.fakes.brand_queries import (
    DEMO_BRAND_B_ID,
    DEMO_BRAND_PRAN_ID,
    DEMO_BRAND_SUNSILK_ID,
    DEMO_SKU_B_ID,
    DEMO_SKU_PRAN_ID,
    DEMO_SKU_SUNSILK_ID,
    FakeBrandQueryRepository,
)
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.network import (
    DEMO_COLLECTOR_ID,
    FakeCollectorRepository,
    FakeCompanyRepository,
    FakeShopRepository,
)
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage
from tests.fakes.uow import FakeUnitOfWork

_NOW = datetime(2026, 12, 16, 10, 0, 0, tzinfo=UTC)


async def _build_app() -> tuple[FastAPI, FakeDropoffRepository]:
    settings = Settings(app_env="test", sms_provider="console")
    companies = FakeCompanyRepository.with_demo_company()
    await companies.add_company(
        CompanyRecord(
            id=DEMO_COMPANY_B_ID,
            name="Chittagong Plastics Ltd",
            kind=CompanyKind.PRODUCER,
            created_at=_NOW,
        )
    )
    shops = FakeShopRepository.with_demo_shop()
    await shops.add(
        ShopRecord(
            id=DEMO_OTHER_SHOP_ID,
            code="S-015",
            owner_user_id=None,
            name="Uttara Green Store",
            owner_name="Kamal Mia",
            phone="+8801711000015",
            thana="Uttara",
            address="Sector 7, Uttara, Dhaka",
            lat=23.8759,
            lng=90.3795,
            status=ShopStatus.APPROVED,
            bin_capacity_kg=Kg(Decimal("50.000")),
            bin_current_kg=Kg(Decimal("12.000")),
            commission_bdt_per_kg=Taka(Decimal("3.00")),
            applied_at=_NOW,
            approved_at=_NOW,
            approved_by=DEMO_ADMIN_USER_ID,
        )
    )
    dropoffs = FakeDropoffRepository(shops=shops)
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    brand_queries = FakeBrandQueryRepository.with_demo_catalog(
        companies=companies,
        shops=shops,
        dropoffs=dropoffs,
    )

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox)

    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        shop_repo=shops,
        collector_repo=FakeCollectorRepository.with_demo_collector(),
        company_repo=companies,
        brand_query_repo=brand_queries,
        uow_factory=_uow_factory,
        storage=FakeObjectStorage(),
        password_hasher=FakePasswordHasher(),
        token_service=PyJwtTokenService(secret=settings.jwt_secret),
        sms_sender=FakeSmsSender(),
        clock=lambda: _NOW,
    )
    return create_app(settings=settings, container=container), dropoffs


async def _add_dropoff_with_shares(
    dropoffs: FakeDropoffRepository,
    *,
    code: str,
    shop_id: UUID,
    status: DropoffStatus,
    decided_at: datetime,
    shares: list[BrandShareRecord],
) -> UUID:
    d_id = uuid4()
    total_kg = sum((s.kg.value for s in shares), Decimal("0.000"))
    await dropoffs.add(
        DropoffRecord(
            id=d_id,
            code=code,
            shop_id=shop_id,
            collector_id=DEMO_COLLECTOR_ID,
            typed_kg=Kg(total_kg),
            all_items_on_mat=False,
            reward=RewardType.BKASH,
            status=status,
            idempotency_key=f"idem:{code}",
            received_at=decided_at,
            decided_at=decided_at,
        )
    )
    await dropoffs.save_shares(d_id, shares)
    return d_id


async def _login_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def test_brand_progress_five_categories_targets_and_excludes_non_verified() -> None:
    app, dropoffs = await _build_app()

    # Paid drop-off at Mirpur: 600 kg Sunsilk (flexible), 300 kg Pran (rigid), 50 kg unattributed.
    await _add_dropoff_with_shares(
        dropoffs,
        code="D-4001",
        shop_id=DEMO_SHOP_ID,
        status=DropoffStatus.PAID,
        decided_at=datetime(2026, 12, 10, 8, 0, 0, tzinfo=UTC),
        shares=[
            BrandShareRecord(
                brand_id=DEMO_BRAND_SUNSILK_ID,
                sku_id=DEMO_SKU_SUNSILK_ID,
                epr_category=EprCategory.FLEXIBLE,
                items=200,
                share_pct=Decimal("63.16"),
                kg=Kg(Decimal("600.000")),
            ),
            BrandShareRecord(
                brand_id=DEMO_BRAND_PRAN_ID,
                sku_id=DEMO_SKU_PRAN_ID,
                epr_category=EprCategory.RIGID,
                items=40,
                share_pct=Decimal("31.58"),
                kg=Kg(Decimal("300.000")),
            ),
            BrandShareRecord(
                brand_id=None,
                sku_id=None,
                epr_category=EprCategory.FLEXIBLE,
                items=15,
                share_pct=Decimal("5.26"),
                kg=Kg(Decimal("50.000")),
            ),
        ],
    )
    # Approved drop-off at Uttara: 150 kg Sunsilk (flexible) -> MUST count.
    await _add_dropoff_with_shares(
        dropoffs,
        code="D-4002",
        shop_id=DEMO_OTHER_SHOP_ID,
        status=DropoffStatus.APPROVED,
        decided_at=datetime(2026, 11, 15, 8, 0, 0, tzinfo=UTC),
        shares=[
            BrandShareRecord(
                brand_id=DEMO_BRAND_SUNSILK_ID,
                sku_id=DEMO_SKU_SUNSILK_ID,
                epr_category=EprCategory.FLEXIBLE,
                items=60,
                share_pct=Decimal("100.00"),
                kg=Kg(Decimal("150.000")),
            ),
        ],
    )
    # Held, blocked, and rejected drop-offs -> MUST NEVER count (FR-EPR-03).
    for idx, bad_status in enumerate(
        (DropoffStatus.HELD, DropoffStatus.BLOCKED, DropoffStatus.REJECTED), start=3
    ):
        await _add_dropoff_with_shares(
            dropoffs,
            code=f"D-400{idx}",
            shop_id=DEMO_SHOP_ID,
            status=bad_status,
            decided_at=datetime(2026, 12, 12, 8, 0, 0, tzinfo=UTC),
            shares=[
                BrandShareRecord(
                    brand_id=DEMO_BRAND_SUNSILK_ID,
                    sku_id=DEMO_SKU_SUNSILK_ID,
                    epr_category=EprCategory.FLEXIBLE,
                    items=500,
                    share_pct=Decimal("100.00"),
                    kg=Kg(Decimal("999.000")),
                ),
            ],
        )

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = await _login_headers(client, "brand@shonali.example", "shonali2026")
            resp = await client.get("/api/v1/brand/progress?year=1", headers=headers)
            assert resp.status_code == 200
            body = resp.json()

            assert body["company_id"] == str(DEMO_COMPANY_A_ID)
            assert body["company_name"] == "Dhaka Circular PRO (Demo)"
            assert body["epr_year"] == 1
            assert body["unattributed_kg"] == "50.000"

            by_cat = {c["category"]: c for c in body["categories"]}
            assert list(by_cat.keys()) == ["rigid", "flexible", "eps", "single_use", "other"]

            # Flexible: placed=20000, target=15%=3000.000, collected=600+150=750.000 -> 25.0%.
            assert by_cat["flexible"]["target_kg"] == "3000.000"
            assert by_cat["flexible"]["collected_kg"] == "750.000"
            assert by_cat["flexible"]["progress_pct"] == "25.0"

            # Rigid: placed=10000, target=15%=1500.000, collected=300.000 -> 20.0%.
            assert by_cat["rigid"]["target_kg"] == "1500.000"
            assert by_cat["rigid"]["collected_kg"] == "300.000"
            assert by_cat["rigid"]["progress_pct"] == "20.0"

            # Zero-collection categories still appear with 0.0%.
            assert by_cat["eps"]["collected_kg"] == "0.000"
            assert by_cat["eps"]["progress_pct"] == "0.0"

            # Thana breakdown sorted by kg descending.
            assert body["thanas"] == [
                {"thana": "Mirpur", "collected_kg": "900.000", "dropoffs_count": 1},
                {"thana": "Uttara", "collected_kg": "150.000", "dropoffs_count": 1},
            ]

            # Year 3 falls back to BR-14 default 30% collect / 15% recycle targets.
            y3_resp = await client.get("/api/v1/brand/progress?year=3", headers=headers)
            assert y3_resp.status_code == 200
            y3_flex = next(c for c in y3_resp.json()["categories"] if c["category"] == "flexible")
            assert y3_flex["collect_target_pct"] == "30.00"
            assert y3_flex["recycle_target_pct"] == "15.00"


async def test_brand_trend_shops_and_skus_destination_mapping() -> None:
    app, dropoffs = await _build_app()

    # Old drop-off outside 2-month window (September 2026).
    await _add_dropoff_with_shares(
        dropoffs,
        code="D-4101",
        shop_id=DEMO_SHOP_ID,
        status=DropoffStatus.PAID,
        decided_at=datetime(2026, 9, 10, 8, 0, 0, tzinfo=UTC),
        shares=[
            BrandShareRecord(
                brand_id=DEMO_BRAND_SUNSILK_ID,
                sku_id=DEMO_SKU_SUNSILK_ID,
                epr_category=EprCategory.FLEXIBLE,
                items=10,
                share_pct=Decimal("100.00"),
                kg=Kg(Decimal("20.000")),
            )
        ],
    )
    # November & December drop-offs across two shops & two SKUs.
    await _add_dropoff_with_shares(
        dropoffs,
        code="D-4102",
        shop_id=DEMO_OTHER_SHOP_ID,
        status=DropoffStatus.PAID,
        decided_at=datetime(2026, 11, 20, 8, 0, 0, tzinfo=UTC),
        shares=[
            BrandShareRecord(
                brand_id=DEMO_BRAND_PRAN_ID,
                sku_id=DEMO_SKU_PRAN_ID,
                epr_category=EprCategory.RIGID,
                items=30,
                share_pct=Decimal("100.00"),
                kg=Kg(Decimal("45.000")),
            )
        ],
    )
    await _add_dropoff_with_shares(
        dropoffs,
        code="D-4103",
        shop_id=DEMO_SHOP_ID,
        status=DropoffStatus.PAID,
        decided_at=datetime(2026, 12, 5, 8, 0, 0, tzinfo=UTC),
        shares=[
            BrandShareRecord(
                brand_id=DEMO_BRAND_SUNSILK_ID,
                sku_id=DEMO_SKU_SUNSILK_ID,
                epr_category=EprCategory.FLEXIBLE,
                items=100,
                share_pct=Decimal("100.00"),
                kg=Kg(Decimal("80.000")),
            )
        ],
    )

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = await _login_headers(client, "brand@shonali.example", "shonali2026")

            # Trend with months=2 includes only Nov & Dec (excludes Sep).
            trend_resp = await client.get("/api/v1/brand/trend?months=2", headers=headers)
            assert trend_resp.status_code == 200
            assert trend_resp.json()["months"] == [
                {"month": "2026-11", "collected_kg": "45.000", "dropoffs_count": 1},
                {"month": "2026-12", "collected_kg": "80.000", "dropoffs_count": 1},
            ]

            # Partner shops map ordered by collected_kg desc.
            shops_resp = await client.get("/api/v1/brand/shops", headers=headers)
            assert shops_resp.status_code == 200
            shops_items = shops_resp.json()["items"]
            assert [s["code"] for s in shops_items] == ["S-014", "S-015"]
            assert shops_items[0]["collected_kg"] == "100.000"
            assert shops_items[0]["dropoffs_count"] == 2
            assert shops_items[1]["collected_kg"] == "45.000"

            # SKU breakdown maps multilayer -> energy_recovery and pet -> recycler (FR-PICK-03).
            skus_resp = await client.get("/api/v1/brand/skus", headers=headers)
            assert skus_resp.status_code == 200
            skus = {item["brand"]: item for item in skus_resp.json()["items"]}
            assert skus["sunsilk"]["items"] == 110
            assert skus["sunsilk"]["kg"] == "100.000"
            assert skus["sunsilk"]["destination_kind"] == "energy_recovery"
            assert skus["pran"]["items"] == 30
            assert skus["pran"]["kg"] == "45.000"
            assert skus["pran"]["destination_kind"] == "recycler"


async def test_brand_endpoints_enforce_strict_tenant_isolation_and_rbac() -> None:
    app, dropoffs = await _build_app()

    # Seed verified kg ONLY for Company B.
    await _add_dropoff_with_shares(
        dropoffs,
        code="D-4201",
        shop_id=DEMO_SHOP_ID,
        status=DropoffStatus.PAID,
        decided_at=datetime(2026, 12, 10, 8, 0, 0, tzinfo=UTC),
        shares=[
            BrandShareRecord(
                brand_id=DEMO_BRAND_B_ID,
                sku_id=DEMO_SKU_B_ID,
                epr_category=EprCategory.FLEXIBLE,
                items=50,
                share_pct=Decimal("100.00"),
                kg=Kg(Decimal("120.000")),
            )
        ],
    )

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Unauthenticated -> 401.
            assert (await client.get("/api/v1/brand/progress")).status_code == 401

            # 2. Shopkeeper -> 403.
            otp_resp = await client.post("/api/v1/auth/otp/request", json={"phone": "01711000014"})
            verify_resp = await client.post(
                "/api/v1/auth/otp/verify",
                json={"phone": "01711000014", "code": otp_resp.json()["simulated_code"]},
            )
            shop_headers = {"Authorization": f"Bearer {verify_resp.json()['access_token']}"}
            shop_resp = await client.get("/api/v1/brand/progress", headers=shop_headers)
            assert shop_resp.status_code == 403

            # 3. Brand A sees 0 kg (never Company B's 120 kg), and cross-tenant company_id -> 404.
            brand_a_headers = await _login_headers(client, "brand@shonali.example", "shonali2026")
            prog_a = await client.get("/api/v1/brand/progress?year=1", headers=brand_a_headers)
            assert prog_a.status_code == 200
            flex_a = next(c for c in prog_a.json()["categories"] if c["category"] == "flexible")
            assert flex_a["collected_kg"] == "0.000"
            skus_a = await client.get("/api/v1/brand/skus", headers=brand_a_headers)
            assert skus_a.json()["items"] == []

            cross_tenant = await client.get(
                f"/api/v1/brand/progress?year=1&company_id={DEMO_COMPANY_B_ID}",
                headers=brand_a_headers,
            )
            assert cross_tenant.status_code == 404
            assert cross_tenant.headers["content-type"].startswith("application/problem+json")

            # 4. Admin requires company_id (422 if omitted) and can inspect Company B (200).
            admin_headers = await _login_headers(client, "admin@phero.example", "phero-admin")
            admin_missing = await client.get("/api/v1/brand/progress", headers=admin_headers)
            assert admin_missing.status_code == 422

            prog_b = await client.get(
                f"/api/v1/brand/progress?year=1&company_id={DEMO_COMPANY_B_ID}",
                headers=admin_headers,
            )
            assert prog_b.status_code == 200
            assert prog_b.json()["company_name"] == "Chittagong Plastics Ltd"
            flex_b = next(c for c in prog_b.json()["categories"] if c["category"] == "flexible")
            assert flex_b["collected_kg"] == "120.000"


def test_sqlalchemy_brand_query_repo_conforms_to_protocol() -> None:
    def _check(repo: SqlAlchemyBrandQueryRepository) -> BrandQueryRepository:
        return repo

    assert callable(_check)
