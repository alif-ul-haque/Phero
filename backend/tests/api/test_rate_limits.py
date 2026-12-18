"""Limits against guessing passwords and flooding the server (NFR-SEC-03), and safe headers."""

from __future__ import annotations

from httpx import ASGITransport, AsyncClient, Response

from phero.config import Settings
from phero.container import Container
from phero.presentation.main import create_app
from tests.api.test_dropoffs_submit_and_sse import _build_env, _otp_headers
from tests.fakes.auth import FakeAuthRepository, FakePasswordHasher
from tests.fakes.sms import FakeSmsSender

LOGIN = {"email": "nobody@example.com", "password": "wrong-password"}


def _client(settings: Settings) -> AsyncClient:
    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        password_hasher=FakePasswordHasher(),
        sms_sender=FakeSmsSender(),
    )
    app = create_app(settings=settings, container=container)
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _refused(answer: Response) -> bool:
    return answer.status_code == 429 and answer.json()["code"] == "RATE_LIMITED"


async def test_login_codes_are_limited_per_phone_however_it_is_written() -> None:
    async with _client(Settings(app_env="test", otp_per_min=2)) as client:
        url = "/api/v1/auth/otp/request"
        for phone in ("01711-000014", "+8801711000014"):
            assert (await client.post(url, json={"phone": phone})).status_code == 200
        assert _refused(await client.post(url, json={"phone": "01711000014"}))
        assert not _refused(await client.post(url, json={"phone": "01711-000015"}))


async def test_password_tries_are_limited_per_address() -> None:
    async with _client(Settings(app_env="test", logins_per_min=3)) as client:
        url = "/api/v1/auth/login"
        for _ in range(3):
            answer = await client.post(url, json=LOGIN, headers={"X-Real-IP": "203.0.113.7"})
            assert answer.status_code == 401
        assert _refused(await client.post(url, json=LOGIN, headers={"X-Real-IP": "203.0.113.7"}))
        assert not _refused(
            await client.post(url, json=LOGIN, headers={"X-Real-IP": "203.0.113.8"})
        )


async def test_uploads_are_limited_per_shop() -> None:
    container, *_ = _build_env()
    app = create_app(settings=container.settings, container=container)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        headers = await _otp_headers(client, "01711-000014")
        other = await _otp_headers(client, "01711-000015")
        url = "/api/v1/dropoffs/00000000-0000-4000-8000-00000000abcd/retake"
        photo = {"mat_photo": ("mat.jpg", b"not a photo", "image/jpeg")}
        for _ in range(container.settings.uploads_per_min):
            assert (await client.post(url, headers=headers, files=photo)).status_code != 429
        assert _refused(await client.post(url, headers=headers, files=photo))
        assert not _refused(await client.post(url, headers=other, files=photo))


async def test_https_only_header_is_sent_in_production() -> None:
    secret = "a-long-random-secret-for-this-test-only"
    for settings, expected in (
        (Settings(app_env="prod", jwt_secret=secret), "max-age=31536000"),
        (Settings(app_env="test"), None),
    ):
        container = Container.from_settings(settings, auth_repo=FakeAuthRepository())
        app = create_app(settings=settings, container=container)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            answer = await client.get("/healthz")
        assert answer.headers.get("Strict-Transport-Security") == expected
        assert answer.headers["X-Content-Type-Options"] == "nosniff"
