"""API tests for BE-04: shops, admin shop decisions, collectors, and brand accounts."""

from __future__ import annotations

from httpx import ASGITransport, AsyncClient

from phero.application.ports.auth import PasswordHasher
from phero.config import Settings
from phero.container import Container
from phero.infrastructure.auth import Argon2PasswordHasher
from phero.presentation.errors import PROBLEM_JSON_MEDIA_TYPE
from phero.presentation.main import create_app
from tests.fakes.auth import FakeAuthRepository, FakePasswordHasher
from tests.fakes.network import (
    FakeCollectorRepository,
    FakeCompanyRepository,
    FakeShopRepository,
)
from tests.fakes.sms import FakeSmsSender


def _build_test_app(*, use_argon2: bool = False) -> Container:
    settings = Settings(app_env="test", sms_provider="console")
    hasher: PasswordHasher = Argon2PasswordHasher() if use_argon2 else FakePasswordHasher()
    return Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(hasher=hasher),
        shop_repo=FakeShopRepository.with_demo_shop(),
        collector_repo=FakeCollectorRepository.with_demo_collector(),
        company_repo=FakeCompanyRepository.with_demo_company(),
        password_hasher=hasher,
        sms_sender=FakeSmsSender(),
    )


async def _login_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _otp_headers(client: AsyncClient, phone: str) -> dict[str, str]:
    req = await client.post("/api/v1/auth/otp/request", json={"phone": phone})
    assert req.status_code == 200
    code = req.json()["simulated_code"]
    ver = await client.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": code})
    assert ver.status_code == 200
    return {"Authorization": f"Bearer {ver.json()['access_token']}"}


async def test_shop_application_pending_block_and_admin_approval_flow() -> None:
    container = _build_test_app()
    app = create_app(settings=container.settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Public shop application starts as pending (FR-SHOP-01).
            apply_resp = await client.post(
                "/api/v1/shops",
                json={
                    "name": "Karim Corner Shop",
                    "owner_name": "Abdul Karim",
                    "phone": "01811-220022",
                    "thana": "Mirpur",
                    "address": "Road 4, Section 10, Mirpur",
                    "lat": 23.8091,
                    "lng": 90.3740,
                },
            )
            assert apply_resp.status_code == 201
            new_shop = apply_resp.json()
            assert new_shop["status"] == "pending"
            assert new_shop["bin_fill_pct"] == "0.0"

            # 2. New shopkeeper signs in via OTP and sees pending status on /shops/me.
            new_shop_headers = await _otp_headers(client, "01811220022")
            me_shop = await client.get("/api/v1/shops/me", headers=new_shop_headers)
            assert me_shop.status_code == 200
            assert me_shop.json()["id"] == new_shop["id"]
            assert me_shop.json()["status"] == "pending"

            # 3. Pending shop cannot register collectors (FR-SHOP-02 -> 403 SHOP_NOT_APPROVED).
            blocked = await client.post(
                "/api/v1/collectors",
                headers=new_shop_headers,
                json={
                    "phone": "01911-334455",
                    "name": "Shefali",
                    "payout_msisdn": "01911-334455",
                    "reward_pref": "bkash",
                    "consent_granted": True,
                },
            )
            assert blocked.status_code == 403
            assert blocked.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
            assert blocked.json()["code"] == "SHOP_NOT_APPROVED"

            # 4. Non-admin cannot access admin shop queue.
            non_admin_resp = await client.get("/api/v1/admin/shops", headers=new_shop_headers)
            assert non_admin_resp.status_code == 403

            # 5. Admin sees shop in pending queue and approves it.
            admin_headers = await _login_headers(client, "admin@phero.example", "phero-admin")
            queue = await client.get("/api/v1/admin/shops?status=pending", headers=admin_headers)
            assert queue.status_code == 200
            assert any(item["id"] == new_shop["id"] for item in queue.json()["items"])

            approve = await client.post(
                f"/api/v1/admin/shops/{new_shop['id']}/decision",
                headers=admin_headers,
                json={"decision": "approve", "note": "Verified on visit"},
            )
            assert approve.status_code == 200
            assert approve.json()["status"] == "approved"

            # Second decision on an already-approved shop returns 409 conflict.
            again = await client.post(
                f"/api/v1/admin/shops/{new_shop['id']}/decision",
                headers=admin_headers,
                json={"decision": "reject", "note": "Late"},
            )
            assert again.status_code == 409
            assert again.json()["code"] == "INVALID_SHOP_STATE"

            # 6. Now approved, the shopkeeper can register a collector with consent.
            created = await client.post(
                "/api/v1/collectors",
                headers=new_shop_headers,
                json={
                    "phone": "01911-334455",
                    "name": "Shefali",
                    "payout_msisdn": "01911-334455",
                    "reward_pref": "bkash",
                    "consent_granted": True,
                },
            )
            assert created.status_code == 201
            col = created.json()
            assert col["consent_at"] is not None
            assert col["msisdn_masked"] == "01911-••4455"


async def test_collector_phone_lookup_ignores_dashes_spaces_and_blocks_duplicates() -> None:
    container = _build_test_app()
    app = create_app(settings=container.settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            shop_headers = await _otp_headers(client, "01711-000014")

            # FR-SHOP-04: "01712-344521" and "01712344521" find the exact same collector.
            r1 = await client.get("/api/v1/collectors?phone=01712-344521", headers=shop_headers)
            r2 = await client.get("/api/v1/collectors?phone=01712344521", headers=shop_headers)
            r3 = await client.get(
                "/api/v1/collectors",
                params={"phone": "+880 1712 344521"},
                headers=shop_headers,
            )
            assert r1.status_code == r2.status_code == r3.status_code == 200
            assert len(r1.json()["items"]) == 1
            assert r1.json()["items"][0]["code"] == "P-0217"
            assert r1.json()["items"][0]["id"] == r2.json()["items"][0]["id"]
            assert r2.json()["items"][0]["id"] == r3.json()["items"][0]["id"]

            # Duplicate phone registration returns 409 COLLECTOR_EXISTS.
            dup = await client.post(
                "/api/v1/collectors",
                headers=shop_headers,
                json={
                    "phone": "01712344521",
                    "name": "Duplicate Rokeya",
                    "payout_msisdn": "01712344521",
                    "reward_pref": "bkash",
                    "consent_granted": True,
                },
            )
            assert dup.status_code == 409
            assert dup.json()["code"] == "COLLECTOR_EXISTS"


async def test_admin_creates_company_and_brand_user_who_can_login_with_argon2() -> None:
    container = _build_test_app(use_argon2=True)
    app = create_app(settings=container.settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            admin_headers = await _login_headers(client, "admin@phero.example", "phero-admin")

            comp_resp = await client.post(
                "/api/v1/admin/companies",
                headers=admin_headers,
                json={"name": "Meghna FMCG Demo", "kind": "brand_owner"},
            )
            assert comp_resp.status_code == 201
            company_id = comp_resp.json()["id"]

            user_resp = await client.post(
                "/api/v1/admin/brand-users",
                headers=admin_headers,
                json={
                    "company_id": company_id,
                    "email": "epr@meghna.example",
                    "display_name": "Farhana Akter",
                    "password": "secure-password-2026",
                },
            )
            assert user_resp.status_code == 201
            assert user_resp.json()["company_id"] == company_id

            # Newly created brand user logs in immediately with Argon2 verification.
            login_resp = await client.post(
                "/api/v1/auth/login",
                json={"email": "epr@meghna.example", "password": "secure-password-2026"},
            )
            assert login_resp.status_code == 200
            assert login_resp.json()["user"]["company_id"] == company_id
            assert login_resp.json()["user"]["role"] == "brand"
