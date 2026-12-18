"""API & acceptance tests for BE-14: auditor share links and public audit view (FR-LED-06)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from phero.application.ports.brand_queries import BrandQueryRepository
from phero.application.ports.dropoffs import (
    BrandShareRecord,
    DropoffImageRecord,
    DropoffRecord,
    IntegrityCheckRecord,
)
from phero.application.ports.network import CompanyRecord
from phero.application.ports.share_links import ShareLinkRepository
from phero.config import Settings
from phero.container import Container
from phero.domain.model.ledger import LedgerEvent
from phero.domain.values import (
    CompanyKind,
    DropoffStatus,
    EprCategory,
    Kg,
    LedgerEventType,
    RewardType,
    Taka,
)
from phero.infrastructure.auth import PyJwtTokenService
from phero.infrastructure.db.repositories.brand_queries import SqlAlchemyBrandQueryRepository
from phero.infrastructure.db.repositories.share_links import SqlAlchemyShareLinkRepository
from phero.presentation.main import create_app
from tests.fakes.auth import (
    DEMO_COMPANY_B_ID,
    DEMO_SHOP_ID,
    FakeAuthRepository,
    FakePasswordHasher,
)
from tests.fakes.brand_queries import (
    DEMO_BRAND_B_ID,
    DEMO_BRAND_SUNSILK_ID,
    DEMO_SKU_B_ID,
    DEMO_SKU_SUNSILK_ID,
    FakeBrandQueryRepository,
)
from tests.fakes.dropoff_queries import FakeDropoffQueryRepository
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.network import (
    DEMO_COLLECTOR_ID,
    FakeCollectorRepository,
    FakeCompanyRepository,
    FakeShopRepository,
)
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.share_links import FakeShareLinkRepository
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage
from tests.fakes.uow import FakeUnitOfWork


async def _build_audit_app() -> tuple[
    FastAPI,
    FakeDropoffRepository,
    FakeLedgerRepository,
    FakeObjectStorage,
    list[datetime],
]:
    now = [datetime(2026, 12, 18, 8, 0, 0, tzinfo=UTC)]
    settings = Settings(app_env="test", sms_provider="console")
    companies = FakeCompanyRepository.with_demo_company()
    await companies.add_company(
        CompanyRecord(
            id=DEMO_COMPANY_B_ID,
            name="Chittagong Plastics Ltd",
            kind=CompanyKind.PRODUCER,
            created_at=now[0],
        )
    )
    shops = FakeShopRepository.with_demo_shop()
    collectors = FakeCollectorRepository.with_demo_collector()
    dropoffs = FakeDropoffRepository(shops=shops)
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    storage = FakeObjectStorage()

    brand_queries = FakeBrandQueryRepository.with_demo_catalog(
        companies=companies,
        shops=shops,
        dropoffs=dropoffs,
        ledger=ledger,
        collectors=collectors,
    )
    dropoff_queries = FakeDropoffQueryRepository(
        dropoffs=dropoffs,
        shops=shops,
        collectors=collectors,
        ledger=ledger,
        brand_names={
            DEMO_BRAND_SUNSILK_ID: "sunsilk",
            DEMO_BRAND_B_ID: "other_co",
        },
    )

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox)

    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        shop_repo=shops,
        collector_repo=collectors,
        company_repo=companies,
        dropoff_query_repo=dropoff_queries,
        brand_query_repo=brand_queries,
        share_link_repo=FakeShareLinkRepository(),
        uow_factory=_uow_factory,
        storage=storage,
        password_hasher=FakePasswordHasher(),
        token_service=PyJwtTokenService(secret=settings.jwt_secret),
        sms_sender=FakeSmsSender(),
        clock=lambda: now[0],
    )
    return create_app(settings=settings, container=container), dropoffs, ledger, storage, now


async def _seed_batch(
    dropoffs: FakeDropoffRepository,
    ledger: FakeLedgerRepository,
    storage: FakeObjectStorage,
    *,
    code: str,
    status: DropoffStatus,
    brand_id: UUID,
    sku_id: UUID,
    kg: Decimal,
    when: datetime,
) -> UUID:
    d_id = uuid4()
    await dropoffs.add(
        DropoffRecord(
            id=d_id,
            code=code,
            shop_id=DEMO_SHOP_ID,
            collector_id=DEMO_COLLECTOR_ID,
            typed_kg=Kg(kg),
            all_items_on_mat=False,
            reward=RewardType.BKASH,
            status=status,
            idempotency_key=f"idem:{code}",
            received_at=when,
            decided_at=when,
            payout_bdt=Taka(Decimal("34.00")) if status == DropoffStatus.PAID else None,
            commission_bdt=Taka(Decimal("8.40")) if status == DropoffStatus.PAID else None,
            gps_lat=23.8069,
            gps_lng=90.3687,
            gps_distance_m=12.5,
        )
    )
    key = f"dropoffs/{d_id}/mat_0.jpg"
    await storage.put(key, b"fake-jpeg", "image/jpeg")
    await dropoffs.add_images(
        d_id,
        [
            DropoffImageRecord(
                id=uuid4(),
                dropoff_id=d_id,
                kind="mat",
                attempt=0,
                storage_key=key,
                sha256="a" * 64,
                width=1280,
                height=720,
            )
        ],
    )
    await dropoffs.save_shares(
        d_id,
        [
            BrandShareRecord(
                brand_id=brand_id,
                sku_id=sku_id,
                epr_category=EprCategory.FLEXIBLE,
                items=25,
                share_pct=Decimal("100.00"),
                kg=Kg(kg),
            )
        ],
    )
    await dropoffs.save_checks(
        d_id,
        [IntegrityCheckRecord(code="GPS_FAR", result="pass", value="12.5", threshold="100")],
    )
    await ledger.append(
        LedgerEvent(
            event_type=LedgerEventType.DROPOFF_ACCEPTED,
            entity_type="dropoff",
            entity_id=d_id,
            payload={"dropoff_code": code, "typed_kg": f"{kg:.3f}"},
            image_sha256=("a" * 64,),
        )
    )
    return d_id


async def _login_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def test_share_link_create_list_audit_overview_detail_and_revoke_uc05() -> None:
    app, dropoffs, ledger, storage, now = await _build_audit_app()
    batch_id = await _seed_batch(
        dropoffs,
        ledger,
        storage,
        code="D-6001",
        status=DropoffStatus.PAID,
        brand_id=DEMO_BRAND_SUNSILK_ID,
        sku_id=DEMO_SKU_SUNSILK_ID,
        kg=Decimal("300.000"),
        when=now[0],
    )

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = await _login_headers(client, "brand@shonali.example", "shonali2026")

            # 1. Create share link (token returned once).
            create_resp = await client.post(
                "/api/v1/brand/share-links",
                headers=headers,
                json={"expires_in_days": 14},
            )
            assert create_resp.status_code == 201
            created = create_resp.json()
            token = created["token"]
            link_id = created["id"]
            assert token is not None and len(token) >= 32
            assert created["audit_path"] == f"/verify/{token}"
            assert created["revoked_at"] is None

            # 2. List share links never exposes the plaintext token again.
            list_resp = await client.get("/api/v1/brand/share-links", headers=headers)
            assert list_resp.status_code == 200
            items = list_resp.json()["items"]
            assert len(items) == 1
            assert items[0]["id"] == link_id
            assert items[0]["token"] is None
            assert items[0]["audit_path"] is None

            # 3. Public auditor opens overview without login (UC-05).
            audit_resp = await client.get(f"/api/v1/audit/{token}?year=1")
            assert audit_resp.status_code == 200
            overview = audit_resp.json()
            assert overview["company_name"] == "Dhaka Circular PRO (Demo)"
            assert overview["ledger_ok"] is True
            assert overview["latest_seq"] == 1
            assert len(overview["categories"]) == 5
            flex = next(c for c in overview["categories"] if c["category"] == "flexible")
            assert flex["collected_kg"] == "300.000"
            assert [b["code"] for b in overview["batches"]] == ["D-6001"]

            # 4. Public auditor opens verified batch detail with presigned photo URLs & ledger refs.
            detail_resp = await client.get(f"/api/v1/audit/{token}/dropoffs/{batch_id}")
            assert detail_resp.status_code == 200
            detail = detail_resp.json()
            assert detail["code"] == "D-6001"
            assert len(detail["images"]) == 1
            assert detail["images"][0]["url"].startswith("https://")
            assert detail["checks"][0]["code"] == "GPS_FAR"
            assert detail["ledger"][0]["seq"] == 1

            # 5. Revoke link -> public endpoints immediately return 404 (FR-LED-06).
            revoke_resp = await client.delete(
                f"/api/v1/brand/share-links/{link_id}",
                headers=headers,
            )
            assert revoke_resp.status_code == 204

            after_revoke_overview = await client.get(f"/api/v1/audit/{token}")
            assert after_revoke_overview.status_code == 404
            assert after_revoke_overview.headers["content-type"].startswith(
                "application/problem+json"
            )
            after_revoke_detail = await client.get(f"/api/v1/audit/{token}/dropoffs/{batch_id}")
            assert after_revoke_detail.status_code == 404


async def test_expired_and_unknown_share_links_return_404() -> None:
    app, _dropoffs, _ledger, _storage, now = await _build_audit_app()

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Unknown token -> 404.
            unknown = await client.get("/api/v1/audit/not-a-real-token")
            assert unknown.status_code == 404

            headers = await _login_headers(client, "brand@shonali.example", "shonali2026")
            create_resp = await client.post(
                "/api/v1/brand/share-links",
                headers=headers,
                json={"expires_in_days": 1},
            )
            assert create_resp.status_code == 201
            token = create_resp.json()["token"]

            # Valid right now.
            assert (await client.get(f"/api/v1/audit/{token}")).status_code == 200

            # Advance clock past 1-day expiry -> 404 problem+json.
            now[0] += timedelta(days=1, seconds=1)
            expired = await client.get(f"/api/v1/audit/{token}")
            assert expired.status_code == 404
            assert expired.headers["content-type"].startswith("application/problem+json")


async def test_audit_and_share_links_enforce_strict_tenant_isolation_and_rbac_at11() -> None:
    app, dropoffs, ledger, storage, now = await _build_audit_app()

    # Company B's verified drop-off and Company A's HELD (unverified) drop-off.
    company_b_dropoff = await _seed_batch(
        dropoffs,
        ledger,
        storage,
        code="D-6101",
        status=DropoffStatus.PAID,
        brand_id=DEMO_BRAND_B_ID,
        sku_id=DEMO_SKU_B_ID,
        kg=Decimal("50.000"),
        when=now[0],
    )
    held_dropoff = await _seed_batch(
        dropoffs,
        ledger,
        storage,
        code="D-6102",
        status=DropoffStatus.HELD,
        brand_id=DEMO_BRAND_SUNSILK_ID,
        sku_id=DEMO_SKU_SUNSILK_ID,
        kg=Decimal("80.000"),
        when=now[0],
    )

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Unauthenticated -> 401.
            assert (await client.get("/api/v1/brand/share-links")).status_code == 401

            # Shopkeeper -> 403.
            otp = await client.post("/api/v1/auth/otp/request", json={"phone": "01711000014"})
            verify = await client.post(
                "/api/v1/auth/otp/verify",
                json={"phone": "01711000014", "code": otp.json()["simulated_code"]},
            )
            shop_headers = {"Authorization": f"Bearer {verify.json()['access_token']}"}
            assert (
                await client.post(
                    "/api/v1/brand/share-links",
                    headers=shop_headers,
                    json={"expires_in_days": 7},
                )
            ).status_code == 403

            # Brand A creates a share link.
            brand_a_headers = await _login_headers(client, "brand@shonali.example", "shonali2026")
            link_resp = await client.post(
                "/api/v1/brand/share-links",
                headers=brand_a_headers,
                json={"expires_in_days": 7},
            )
            assert link_resp.status_code == 201
            token_a = link_resp.json()["token"]
            link_a_id = link_resp.json()["id"]

            # Brand A's public audit token cannot inspect Company B's batch OR a HELD batch (404).
            resp_b = await client.get(f"/api/v1/audit/{token_a}/dropoffs/{company_b_dropoff}")
            assert resp_b.status_code == 404
            resp_held = await client.get(f"/api/v1/audit/{token_a}/dropoffs/{held_dropoff}")
            assert resp_held.status_code == 404

            # Brand B cannot revoke Brand A's share link -> 404 (AT-11).
            brand_b_headers = await _login_headers(client, "brand@other.example", "other2026")
            cross_revoke = await client.delete(
                f"/api/v1/brand/share-links/{link_a_id}",
                headers=brand_b_headers,
            )
            assert cross_revoke.status_code == 404
            assert cross_revoke.headers["content-type"].startswith("application/problem+json")

            # Brand A's link is still active!
            assert (await client.get(f"/api/v1/audit/{token_a}")).status_code == 200


def test_sqlalchemy_share_link_and_brand_repos_conform_to_protocols() -> None:
    def _check(
        share_repo: SqlAlchemyShareLinkRepository,
        brand_repo: SqlAlchemyBrandQueryRepository,
    ) -> tuple[ShareLinkRepository, BrandQueryRepository]:
        return share_repo, brand_repo

    assert callable(_check)
