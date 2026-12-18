"""Unit & API tests for BE-15: bin fill levels & 24h EWMA pickup forecast (FR-PICK-01)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from phero.application.ports.dropoffs import DropoffRecord
from phero.application.ports.logistics import LogisticsQueryRepository
from phero.application.ports.network import ShopRecord
from phero.config import Settings
from phero.container import Container
from phero.domain.services.bin_forecast import compute_ewma_daily_kg, forecast_shop_bin
from phero.domain.values import DropoffStatus, Kg, RewardType, ShopStatus, Taka
from phero.infrastructure.auth import PyJwtTokenService
from phero.infrastructure.db.repositories.logistics import SqlAlchemyLogisticsQueryRepository
from phero.presentation.main import create_app
from tests.fakes.auth import (
    DEMO_ADMIN_USER_ID,
    DEMO_OTHER_SHOP_ID,
    DEMO_SHOP_ID,
    FakeAuthRepository,
    FakePasswordHasher,
)
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.logistics import FakeLogisticsQueryRepository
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

_NOW = datetime(2026, 12, 18, 9, 0, 0, tzinfo=UTC)
_LOW_SHOP_ID = UUID("00000000-0000-4000-8000-000000000016")
_PENDING_SHOP_ID = UUID("00000000-0000-4000-8000-000000000017")


def test_ewma_and_bin_forecast_decimal_math() -> None:
    # Constant 10 kg/day -> EWMA stays exactly 10.000 kg/day.
    assert compute_ewma_daily_kg([Decimal("10")] * 7) == Decimal("10.000")

    # Shop at 35 kg / 50 kg (70%) filling at 10 kg/day -> reaches 40 kg (80%) in 12.0 hours -> due.
    due_soon = forecast_shop_bin(
        bin_capacity_kg=Decimal("50.000"),
        bin_current_kg=Decimal("35.000"),
        daily_kg_series=[Decimal("10.000")] * 7,
    )
    assert due_soon.fill_pct == Decimal("70.0")
    assert due_soon.ewma_daily_kg == Decimal("10.000")
    assert due_soon.projected_24h_kg == Decimal("45.000")
    assert due_soon.projected_24h_fill_pct == Decimal("90.0")
    assert due_soon.hours_to_threshold == Decimal("12.0")
    assert due_soon.due_for_pickup is True

    # Shop already at 42 kg / 50 kg (84%) -> 0.0 hours to threshold, due even with 0 daily rate.
    already_full = forecast_shop_bin(
        bin_capacity_kg=Decimal("50.000"),
        bin_current_kg=Decimal("42.000"),
        daily_kg_series=[Decimal("0.000")] * 7,
    )
    assert already_full.hours_to_threshold == Decimal("0.0")
    assert already_full.due_for_pickup is True

    # Quiet shop at 10 kg / 50 kg -> not due, hours_to_threshold is None.
    quiet = forecast_shop_bin(
        bin_capacity_kg=Decimal("50.000"),
        bin_current_kg=Decimal("10.000"),
        daily_kg_series=[Decimal("0.000")] * 7,
    )
    assert quiet.hours_to_threshold is None
    assert quiet.due_for_pickup is False


async def _build_bins_app() -> tuple[FastAPI, FakeDropoffRepository]:
    settings = Settings(app_env="test", sms_provider="console")
    shops = FakeShopRepository()

    # S-014: already >=80% full (42 / 50 kg = 84%).
    await shops.add(
        ShopRecord(
            id=DEMO_SHOP_ID,
            code="S-014",
            owner_user_id=None,
            name="Jamal Store",
            owner_name="Md. Jamal Uddin",
            phone="+8801711000014",
            thana="Mirpur",
            address="Section 10, Mirpur",
            lat=23.8069,
            lng=90.3687,
            status=ShopStatus.APPROVED,
            bin_capacity_kg=Kg(Decimal("50.000")),
            bin_current_kg=Kg(Decimal("42.000")),
            commission_bdt_per_kg=Taka(Decimal("3.00")),
            applied_at=_NOW - timedelta(days=30),
            approved_at=_NOW - timedelta(days=30),
            approved_by=DEMO_ADMIN_USER_ID,
        )
    )
    # S-015: 34 / 50 kg (68%), but 10 kg/day EWMA -> crosses 80% within 24 h (due!).
    await shops.add(
        ShopRecord(
            id=DEMO_OTHER_SHOP_ID,
            code="S-015",
            owner_user_id=None,
            name="Uttara Green Store",
            owner_name="Kamal Mia",
            phone="+8801711000015",
            thana="Uttara",
            address="Sector 7, Uttara",
            lat=23.8759,
            lng=90.3795,
            status=ShopStatus.APPROVED,
            bin_capacity_kg=Kg(Decimal("50.000")),
            bin_current_kg=Kg(Decimal("34.000")),
            commission_bdt_per_kg=Taka(Decimal("3.00")),
            applied_at=_NOW - timedelta(days=30),
            approved_at=_NOW - timedelta(days=30),
            approved_by=DEMO_ADMIN_USER_ID,
        )
    )
    # S-016: 10 / 50 kg (20%), low flow -> NOT due.
    await shops.add(
        ShopRecord(
            id=_LOW_SHOP_ID,
            code="S-016",
            owner_user_id=None,
            name="Quiet Corner Shop",
            owner_name="Hasan Ali",
            phone="+8801711000016",
            thana="Mirpur",
            address="Section 11, Mirpur",
            lat=23.8120,
            lng=90.3650,
            status=ShopStatus.APPROVED,
            bin_capacity_kg=Kg(Decimal("50.000")),
            bin_current_kg=Kg(Decimal("10.000")),
            commission_bdt_per_kg=Taka(Decimal("3.00")),
            applied_at=_NOW - timedelta(days=30),
            approved_at=_NOW - timedelta(days=30),
            approved_by=DEMO_ADMIN_USER_ID,
        )
    )
    # S-017: PENDING shop -> must be excluded from /admin/bins.
    await shops.add(
        ShopRecord(
            id=_PENDING_SHOP_ID,
            code="S-017",
            owner_user_id=None,
            name="Pending Store",
            owner_name="New Owner",
            phone="+8801711000017",
            thana="Uttara",
            address="Sector 9, Uttara",
            lat=23.8800,
            lng=90.3800,
            status=ShopStatus.PENDING,
            bin_capacity_kg=Kg(Decimal("50.000")),
            bin_current_kg=Kg(Decimal("49.000")),
            commission_bdt_per_kg=Taka(Decimal("3.00")),
            applied_at=_NOW - timedelta(days=1),
        )
    )

    dropoffs = FakeDropoffRepository(shops=shops)
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    logistics_repo = FakeLogisticsQueryRepository(shops=shops, dropoffs=dropoffs)

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox)

    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        shop_repo=shops,
        collector_repo=FakeCollectorRepository.with_demo_collector(),
        company_repo=FakeCompanyRepository.with_demo_company(),
        logistics_query_repo=logistics_repo,
        uow_factory=_uow_factory,
        storage=FakeObjectStorage(),
        password_hasher=FakePasswordHasher(),
        token_service=PyJwtTokenService(secret=settings.jwt_secret),
        sms_sender=FakeSmsSender(),
        clock=lambda: _NOW,
    )
    return create_app(settings=settings, container=container), dropoffs


async def test_admin_bins_ewma_forecast_filtering_and_rbac_fr_pick_01() -> None:
    app, dropoffs = await _build_bins_app()

    # Seed 14 days of 10 kg/day verified drop-offs at S-015 -> EWMA = 10.000 kg/day.
    for day_offset in range(14):
        ts = _NOW - timedelta(days=day_offset)
        await dropoffs.add(
            DropoffRecord(
                id=uuid4(),
                code=f"D-80{day_offset:02d}",
                shop_id=DEMO_OTHER_SHOP_ID,
                collector_id=DEMO_COLLECTOR_ID,
                typed_kg=Kg(Decimal("10.000")),
                all_items_on_mat=False,
                reward=RewardType.BKASH,
                status=DropoffStatus.PAID,
                idempotency_key=f"idem:bins:{day_offset}",
                received_at=ts,
                decided_at=ts,
            )
        )

    # Seed a huge HELD drop-off at S-016 -> must NOT inflate EWMA.
    await dropoffs.add(
        DropoffRecord(
            id=uuid4(),
            code="D-8099",
            shop_id=_LOW_SHOP_ID,
            collector_id=DEMO_COLLECTOR_ID,
            typed_kg=Kg(Decimal("40.000")),
            all_items_on_mat=False,
            reward=RewardType.BKASH,
            status=DropoffStatus.HELD,
            idempotency_key="idem:bins:held",
            received_at=_NOW,
            decided_at=_NOW,
        )
    )

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Unauthenticated -> 401; Brand -> 403.
            assert (await client.get("/api/v1/admin/bins")).status_code == 401
            brand_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "brand@shonali.example", "password": "shonali2026"},
            )
            brand_headers = {"Authorization": f"Bearer {brand_login.json()['access_token']}"}
            brand_resp = await client.get("/api/v1/admin/bins", headers=brand_headers)
            assert brand_resp.status_code == 403

            # Admin gets all 3 approved shops (pending S-017 excluded), 2 due.
            admin_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "admin@phero.example", "password": "phero-admin"},
            )
            admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

            all_resp = await client.get("/api/v1/admin/bins", headers=admin_headers)
            assert all_resp.status_code == 200
            body = all_resp.json()
            assert body["total_shops"] == 3
            assert body["due_count"] == 2
            assert [i["shop_code"] for i in body["items"]] == ["S-015", "S-014", "S-016"]

            by_code = {i["shop_code"]: i for i in body["items"]}
            assert by_code["S-015"]["ewma_daily_kg"] == "10.000"
            assert by_code["S-015"]["projected_24h_fill_pct"] == "88.0"
            assert by_code["S-015"]["due_for_pickup"] is True
            assert by_code["S-014"]["due_for_pickup"] is True
            assert by_code["S-016"]["ewma_daily_kg"] == "0.000"
            assert by_code["S-016"]["due_for_pickup"] is False

            # due_only=true returns only the 2 due shops.
            due_resp = await client.get("/api/v1/admin/bins?due_only=true", headers=admin_headers)
            assert due_resp.status_code == 200
            assert [i["shop_code"] for i in due_resp.json()["items"]] == ["S-015", "S-014"]


def test_sqlalchemy_logistics_repo_conforms_to_protocol() -> None:
    def _check(repo: SqlAlchemyLogisticsQueryRepository) -> LogisticsQueryRepository:
        return repo

    assert callable(_check)
