"""API tests for FR-AUTH-01..05 and AT-11 (OTP, Argon2 login, JWT, role & tenant scope)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from httpx import ASGITransport, AsyncClient

from phero.application.ports.auth import Principal
from phero.config import Settings
from phero.container import Container
from phero.domain.values import UserRole
from phero.infrastructure.auth import Argon2PasswordHasher
from phero.presentation.deps import require_roles
from phero.presentation.errors import PROBLEM_JSON_MEDIA_TYPE
from phero.presentation.main import create_app
from tests.fakes.auth import (
    DEMO_COMPANY_A_ID,
    DEMO_COMPANY_B_ID,
    DEMO_OTHER_SHOP_ID,
    DEMO_SHOP_ID,
    FakeAuthRepository,
    FakePasswordHasher,
)
from tests.fakes.sms import FakeSmsSender


class _MutableClock:
    def __init__(self, start: datetime) -> None:
        self.current = start

    def __call__(self) -> datetime:
        return self.current

    def advance(self, **kwargs: int) -> None:
        self.current = self.current + timedelta(**kwargs)


async def test_shopkeeper_otp_happy_path_me_and_single_use() -> None:
    settings = Settings(app_env="test", sms_provider="console")
    sms = FakeSmsSender()
    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        password_hasher=FakePasswordHasher(),
        sms_sender=sms,
    )
    app = create_app(settings=settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            req_resp = await client.post(
                "/api/v1/auth/otp/request",
                json={"phone": "01711-000014"},
            )
            assert req_resp.status_code == 200
            req_body = req_resp.json()
            assert req_body["simulated"] is True
            code = req_body["simulated_code"]
            assert isinstance(code, str) and len(code) == 6 and code.isdigit()
            assert len(sms.sent_messages) == 1

            # Verify using unformatted local phone; Phone normalization must match.
            verify_resp = await client.post(
                "/api/v1/auth/otp/verify",
                json={"phone": "01711000014", "code": code},
            )
            assert verify_resp.status_code == 200
            session = verify_resp.json()
            assert session["user"]["role"] == "shopkeeper"
            assert session["user"]["shop_id"] == str(DEMO_SHOP_ID)

            me_resp = await client.get(
                "/api/v1/me",
                headers={"Authorization": f"Bearer {session['access_token']}"},
            )
            assert me_resp.status_code == 200
            assert me_resp.json()["shop_id"] == str(DEMO_SHOP_ID)

            # Reusing the same consumed OTP must fail.
            reuse_resp = await client.post(
                "/api/v1/auth/otp/verify",
                json={"phone": "01711000014", "code": code},
            )
            assert reuse_resp.status_code == 401
            assert reuse_resp.json()["code"] == "OTP_CONSUMED"


async def test_otp_enforces_five_attempt_limit_and_five_minute_expiry() -> None:
    clock = _MutableClock(datetime(2026, 12, 15, 10, 0, 0, tzinfo=UTC))
    settings = Settings(app_env="test", sms_provider="console")
    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        password_hasher=FakePasswordHasher(),
        sms_sender=FakeSmsSender(),
        clock=clock,
    )
    app = create_app(settings=settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            req_resp = await client.post(
                "/api/v1/auth/otp/request",
                json={"phone": "01711000014"},
            )
            real_code = req_resp.json()["simulated_code"]
            wrong_code = "000000" if real_code != "000000" else "999999"

            for _ in range(5):
                bad = await client.post(
                    "/api/v1/auth/otp/verify",
                    json={"phone": "01711000014", "code": wrong_code},
                )
                assert bad.status_code == 401
                assert bad.json()["code"] == "OTP_INVALID"

            # 6th attempt is rejected even with the real code (FR-AUTH-01).
            sixth = await client.post(
                "/api/v1/auth/otp/verify",
                json={"phone": "01711000014", "code": real_code},
            )
            assert sixth.status_code == 401
            assert sixth.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
            assert sixth.json()["code"] == "OTP_MAX_ATTEMPTS"

            # Request a fresh OTP, then expire it past 5 minutes.
            req2 = await client.post(
                "/api/v1/auth/otp/request",
                json={"phone": "01711000014"},
            )
            code2 = req2.json()["simulated_code"]
            clock.advance(minutes=5, seconds=1)

            expired = await client.post(
                "/api/v1/auth/otp/verify",
                json={"phone": "01711000014", "code": code2},
            )
            assert expired.status_code == 401
            assert expired.json()["code"] == "OTP_EXPIRED"


async def test_otp_hides_simulated_code_outside_console_mode() -> None:
    settings = Settings(app_env="test", sms_provider="twilio")
    sms = FakeSmsSender()
    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        password_hasher=FakePasswordHasher(),
        sms_sender=sms,
    )
    app = create_app(settings=settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/auth/otp/request",
                json={"phone": "01711000014"},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["simulated"] is False
            assert body["simulated_code"] is None
            assert len(sms.sent_messages) == 1


async def test_email_login_with_real_argon2_and_jwt_expiry() -> None:
    settings = Settings(app_env="test", jwt_ttl_min=60)
    argon2 = Argon2PasswordHasher()
    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(hasher=argon2),
        password_hasher=argon2,
        sms_sender=FakeSmsSender(),
    )
    app = create_app(settings=settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            bad = await client.post(
                "/api/v1/auth/login",
                json={"email": "brand@shonali.example", "password": "wrong-password"},
            )
            assert bad.status_code == 401
            assert bad.json()["code"] == "INVALID_CREDENTIALS"

            ok = await client.post(
                "/api/v1/auth/login",
                json={"email": "BRAND@Shonali.Example", "password": "shonali2026"},
            )
            assert ok.status_code == 200
            token = ok.json()["access_token"]
            assert ok.json()["user"]["company_id"] == str(DEMO_COMPANY_A_ID)

            # Missing & tampered tokens return 401.
            assert (await client.get("/api/v1/me")).status_code == 401
            bad_tok = await client.get("/api/v1/me", headers={"Authorization": "Bearer not.a.jwt"})
            assert bad_tok.status_code == 401
            assert bad_tok.json()["code"] == "INVALID_TOKEN"

            me_resp = await client.get(
                "/api/v1/me",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert me_resp.status_code == 200

            # Issue an already-expired token directly via clock shift (2 hours in the past).
            past_clock = _MutableClock(datetime.now(UTC) - timedelta(hours=2))
            expired_container = Container.from_settings(
                settings,
                auth_repo=FakeAuthRepository.with_demo_users(),
                password_hasher=FakePasswordHasher(),
                sms_sender=FakeSmsSender(),
                clock=past_clock,
            )
            old_token = expired_container.token_service.issue(
                Principal(
                    user_id=UUID("00000000-0000-4000-8000-000000000002"),
                    role=UserRole.BRAND,
                    company_id=DEMO_COMPANY_A_ID,
                ),
                ttl_min=60,
            )
            exp_resp = await client.get(
                "/api/v1/me",
                headers={"Authorization": f"Bearer {old_token}"},
            )
            assert exp_resp.status_code == 401
            assert exp_resp.json()["code"] == "TOKEN_EXPIRED"


async def test_role_enforcement_and_cross_tenant_404_at11() -> None:
    settings = Settings(app_env="test")
    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        password_hasher=FakePasswordHasher(),
        sms_sender=FakeSmsSender(),
    )
    app = create_app(settings=settings, container=container)

    @app.get("/_test/admin-only")
    async def _admin_only(
        _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    ) -> dict[str, bool]:
        return {"ok": True}

    @app.get("/_test/companies/{company_id}/progress")
    async def _company_progress(
        company_id: UUID,
        principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    ) -> dict[str, str]:
        principal.assert_company_access(company_id)
        return {"company_id": str(company_id)}

    @app.get("/_test/shops/{shop_id}/summary")
    async def _shop_summary(
        shop_id: UUID,
        principal: Annotated[
            Principal, Depends(require_roles(UserRole.SHOPKEEPER, UserRole.ADMIN))
        ],
    ) -> dict[str, str]:
        principal.assert_shop_access(shop_id)
        return {"shop_id": str(shop_id)}

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            brand_a_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "brand@shonali.example", "password": "shonali2026"},
            )
            brand_a_headers = {"Authorization": f"Bearer {brand_a_login.json()['access_token']}"}

            admin_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "admin@phero.example", "password": "phero-admin"},
            )
            admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

            otp_req = await client.post(
                "/api/v1/auth/otp/request",
                json={"phone": "01711000014"},
            )
            shop_verify = await client.post(
                "/api/v1/auth/otp/verify",
                json={"phone": "01711000014", "code": otp_req.json()["simulated_code"]},
            )
            shop_headers = {"Authorization": f"Bearer {shop_verify.json()['access_token']}"}

            # Wrong role -> 403 FORBIDDEN.
            forbid = await client.get("/_test/admin-only", headers=shop_headers)
            assert forbid.status_code == 403
            assert forbid.json()["code"] == "FORBIDDEN"

            # AT-11: Brand A sees own company (200), gets 404 for Brand B (never 403!).
            own = await client.get(
                f"/_test/companies/{DEMO_COMPANY_A_ID}/progress",
                headers=brand_a_headers,
            )
            assert own.status_code == 200

            other = await client.get(
                f"/_test/companies/{DEMO_COMPANY_B_ID}/progress",
                headers=brand_a_headers,
            )
            assert other.status_code == 404
            assert other.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
            assert other.json()["code"] == "NOT_FOUND"

            # Admin can read any company.
            admin_read = await client.get(
                f"/_test/companies/{DEMO_COMPANY_B_ID}/progress",
                headers=admin_headers,
            )
            assert admin_read.status_code == 200

            # Shopkeeper sees own shop (200), gets 404 for another shop.
            assert (
                await client.get(f"/_test/shops/{DEMO_SHOP_ID}/summary", headers=shop_headers)
            ).status_code == 200
            other_shop = await client.get(
                f"/_test/shops/{DEMO_OTHER_SHOP_ID}/summary",
                headers=shop_headers,
            )
            assert other_shop.status_code == 404
            assert other_shop.json()["code"] == "NOT_FOUND"
