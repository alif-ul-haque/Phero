"""API tests for BE-11: Picker Passport (FR-PASS-01, FR-PASS-02, UC-08)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from phero.application.ports.dropoffs import DropoffRecord
from phero.application.ports.network import CollectorRecord, ShopRecord
from phero.application.ports.passport import PassportQueryRepository
from phero.config import Settings
from phero.container import Container
from phero.domain.model.ledger import LedgerEvent
from phero.domain.values import (
    DropoffStatus,
    Kg,
    LedgerEventType,
    Phone,
    RewardType,
    ShopStatus,
    Taka,
)
from phero.infrastructure.auth import PyJwtTokenService
from phero.infrastructure.db.repositories.passport import SqlAlchemyPassportQueryRepository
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
from tests.fakes.network import (
    DEMO_COLLECTOR_ID,
    FakeCollectorRepository,
    FakeCompanyRepository,
    FakeShopRepository,
)
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.passport import FakePassportQueryRepository
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage
from tests.fakes.uow import FakeUnitOfWork

_NOW = datetime(2026, 12, 18, 8, 0, 0, tzinfo=UTC)
_NO_CONSENT_COLLECTOR_ID = UUID("00000000-0000-4000-8000-000000000299")


async def _build_passport_app() -> tuple[
    FastAPI,
    FakeDropoffRepository,
    FakeLedgerRepository,
]:
    settings = Settings(app_env="test", sms_provider="console")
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
            bin_current_kg=Kg(Decimal("10.000")),
            commission_bdt_per_kg=Taka(Decimal("3.00")),
            applied_at=_NOW - timedelta(days=90),
            approved_at=_NOW - timedelta(days=90),
            approved_by=DEMO_ADMIN_USER_ID,
        )
    )
    collectors = FakeCollectorRepository.with_demo_collector()
    await collectors.add(
        CollectorRecord(
            id=_NO_CONSENT_COLLECTOR_ID,
            code="P-0299",
            phone=Phone("01819-990011"),
            name="Salma",
            payout_msisdn=Phone("01819-990011"),
            reward_pref=RewardType.BKASH,
            registered_shop_id=DEMO_SHOP_ID,
            daily_cap_kg=Kg(Decimal("15.000")),
            consent_at=None,
            created_at=_NOW - timedelta(days=10),
        )
    )
    dropoffs = FakeDropoffRepository(shops=shops)
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    passport_repo = FakePassportQueryRepository(dropoffs=dropoffs, shops=shops)

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox)

    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        shop_repo=shops,
        collector_repo=collectors,
        company_repo=FakeCompanyRepository.with_demo_company(),
        passport_query_repo=passport_repo,
        uow_factory=_uow_factory,
        storage=FakeObjectStorage(),
        password_hasher=FakePasswordHasher(),
        token_service=PyJwtTokenService(secret=settings.jwt_secret),
        sms_sender=FakeSmsSender(),
        clock=lambda: _NOW,
    )
    return create_app(settings=settings, container=container), dropoffs, ledger


async def _add_dropoff(
    dropoffs: FakeDropoffRepository,
    *,
    code: str,
    collector_id: UUID,
    shop_id: UUID,
    status: DropoffStatus,
    typed_kg: Decimal,
    payout_bdt: Decimal | None,
    when: datetime,
) -> UUID:
    d_id = uuid4()
    await dropoffs.add(
        DropoffRecord(
            id=d_id,
            code=code,
            shop_id=shop_id,
            collector_id=collector_id,
            typed_kg=Kg(typed_kg),
            all_items_on_mat=False,
            reward=RewardType.BKASH,
            status=status,
            idempotency_key=f"idem:{code}",
            received_at=when,
            decided_at=when,
            payout_bdt=Taka(payout_bdt) if payout_bdt is not None else None,
        )
    )
    return d_id


async def _shop_headers(client: AsyncClient) -> dict[str, str]:
    otp = await client.post("/api/v1/auth/otp/request", json={"phone": "01711000014"})
    verify = await client.post(
        "/api/v1/auth/otp/verify",
        json={"phone": "01711000014", "code": otp.json()["simulated_code"]},
    )
    assert verify.status_code == 200
    return {"Authorization": f"Bearer {verify.json()['access_token']}"}


async def test_picker_passport_daily_totals_shops_and_window_fr_pass_01() -> None:
    app, dropoffs, _ledger = await _build_passport_app()

    # 1. Paid drop-off 60 days ago (only in 90-day window, NOT 30-day window).
    await _add_dropoff(
        dropoffs,
        code="D-7001",
        collector_id=DEMO_COLLECTOR_ID,
        shop_id=DEMO_OTHER_SHOP_ID,
        status=DropoffStatus.PAID,
        typed_kg=Decimal("5.000"),
        payout_bdt=Decimal("60.00"),
        when=_NOW - timedelta(days=60),
    )
    # 2. Two paid drop-offs 2 days ago (in both 30-day and 90-day windows).
    await _add_dropoff(
        dropoffs,
        code="D-7002",
        collector_id=DEMO_COLLECTOR_ID,
        shop_id=DEMO_SHOP_ID,
        status=DropoffStatus.PAID,
        typed_kg=Decimal("2.800"),
        payout_bdt=Decimal("34.00"),
        when=_NOW - timedelta(days=2),
    )
    await _add_dropoff(
        dropoffs,
        code="D-7003",
        collector_id=DEMO_COLLECTOR_ID,
        shop_id=DEMO_SHOP_ID,
        status=DropoffStatus.PAID,
        typed_kg=Decimal("1.200"),
        payout_bdt=Decimal("14.00"),
        when=_NOW - timedelta(days=2, hours=-1),
    )
    # 3. Held & blocked drop-offs -> MUST NEVER enter passport totals.
    await _add_dropoff(
        dropoffs,
        code="D-7004",
        collector_id=DEMO_COLLECTOR_ID,
        shop_id=DEMO_SHOP_ID,
        status=DropoffStatus.HELD,
        typed_kg=Decimal("10.000"),
        payout_bdt=None,
        when=_NOW - timedelta(days=1),
    )

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = await _shop_headers(client)

            # 30-day window: only the 2 drop-offs from 2 days ago at S-014.
            resp30 = await client.get(
                f"/api/v1/collectors/{DEMO_COLLECTOR_ID}/passport?days=30",
                headers=headers,
            )
            assert resp30.status_code == 200
            p30 = resp30.json()
            assert p30["collector_code"] == "P-0217"
            assert p30["msisdn_masked"] == "01712-••4521"
            assert p30["can_share"] is True
            assert p30["days"] == 30
            assert p30["total_dropoffs"] == 2
            assert p30["total_verified_kg"] == "4.000"
            assert p30["total_income_bdt"] == "48.00"
            assert len(p30["daily"]) == 1
            assert p30["daily"][0]["verified_kg"] == "4.000"
            assert [s["shop_code"] for s in p30["shops_used"]] == ["S-014"]

            # 90-day window includes the 60-day-old Uttara drop-off too.
            resp90 = await client.get(
                f"/api/v1/collectors/{DEMO_COLLECTOR_ID}/passport?days=90",
                headers=headers,
            )
            assert resp90.status_code == 200
            p90 = resp90.json()
            assert p90["total_dropoffs"] == 3
            assert p90["total_verified_kg"] == "9.000"
            assert p90["total_income_bdt"] == "108.00"
            assert {s["shop_code"] for s in p90["shops_used"]} == {"S-014", "S-015"}


async def test_picker_passport_consent_gate_and_rbac_fr_pass_02() -> None:
    app, _dropoffs, ledger = await _build_passport_app()
    await ledger.append(
        LedgerEvent(
            event_type=LedgerEventType.PAYOUT_SENT,
            entity_type="dropoff",
            entity_id=uuid4(),
            payload={"dropoff_code": "D-7002", "amount_bdt": "34.00"},
        )
    )

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Unauthenticated -> 401.
            unauth = await client.get(f"/api/v1/collectors/{DEMO_COLLECTOR_ID}/passport")
            assert unauth.status_code == 401

            # Brand user -> 403.
            brand_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "brand@shonali.example", "password": "shonali2026"},
            )
            brand_headers = {"Authorization": f"Bearer {brand_login.json()['access_token']}"}
            brand_resp = await client.get(
                f"/api/v1/collectors/{DEMO_COLLECTOR_ID}/passport",
                headers=brand_headers,
            )
            assert brand_resp.status_code == 403

            headers = await _shop_headers(client)

            # Collector WITHOUT consent -> can_share=False and /share returns 403 CONSENT_REQUIRED.
            no_consent = await client.get(
                f"/api/v1/collectors/{_NO_CONSENT_COLLECTOR_ID}/passport",
                headers=headers,
            )
            assert no_consent.status_code == 200
            assert no_consent.json()["can_share"] is False

            blocked_share = await client.get(
                f"/api/v1/collectors/{_NO_CONSENT_COLLECTOR_ID}/passport/share",
                headers=headers,
            )
            assert blocked_share.status_code == 403
            assert blocked_share.headers["content-type"].startswith("application/problem+json")
            assert blocked_share.json()["code"] == "CONSENT_REQUIRED"

            # Collector WITH consent -> /share returns 200 with ledger verification stamp.
            ok_share = await client.get(
                f"/api/v1/collectors/{DEMO_COLLECTOR_ID}/passport/share?days=30",
                headers=headers,
            )
            assert ok_share.status_code == 200
            shared = ok_share.json()
            assert shared["ledger_ok"] is True
            assert shared["latest_seq"] == 1
            assert "01712344521" not in ok_share.text

            # Invalid window -> 422; unknown collector -> 404.
            invalid_days = await client.get(
                f"/api/v1/collectors/{DEMO_COLLECTOR_ID}/passport?days=45",
                headers=headers,
            )
            assert invalid_days.status_code == 422
            missing = await client.get(f"/api/v1/collectors/{uuid4()}/passport", headers=headers)
            assert missing.status_code == 404


def test_sqlalchemy_passport_repo_conforms_to_protocol() -> None:
    def _check(repo: SqlAlchemyPassportQueryRepository) -> PassportQueryRepository:
        return repo

    assert callable(_check)
