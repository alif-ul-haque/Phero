"""Tests for /healthz, /readyz, RFC 9457 problem+json errors, settings, and PII masking."""

from __future__ import annotations

from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient

from phero.config import Settings
from phero.container import Container
from phero.domain.errors import ForbiddenError
from phero.domain.values import Kg, Taka
from phero.infrastructure.logging import mask_phone_text
from phero.presentation.errors import PROBLEM_JSON_MEDIA_TYPE
from phero.presentation.main import create_app
from tests.fakes.readiness import FakeReadinessCheck


async def test_healthz_returns_ok_and_request_id() -> None:
    app = create_app(settings=Settings(app_env="test"))
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/healthz")

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert "x-request-id" in resp.headers


async def test_readyz_returns_200_when_all_probes_pass() -> None:
    settings = Settings(app_env="test")
    container = Container.from_settings(
        settings,
        readiness_checks={
            "db": FakeReadinessCheck(ok=True),
            "models": FakeReadinessCheck(ok=True),
        },
    )
    app = create_app(settings=settings, container=container)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/readyz")

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ready"
    assert body["checks"] == {"db": {"ok": True}, "models": {"ok": True}}


async def test_readyz_returns_503_problem_json_when_probe_fails() -> None:
    settings = Settings(app_env="test")
    container = Container.from_settings(
        settings,
        readiness_checks={
            "db": FakeReadinessCheck(ok=True),
            "models": FakeReadinessCheck(ok=False, detail="ONNX warm-up pending"),
        },
    )
    app = create_app(settings=settings, container=container)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/readyz")

    assert resp.status_code == 503
    assert resp.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    body = resp.json()
    assert body["code"] == "SERVICE_NOT_READY"
    assert body["status"] == 503
    assert body["type"] == "/problems/service-not-ready"
    assert body["checks"]["models"]["ok"] is False


async def test_unknown_route_returns_404_problem_json() -> None:
    app = create_app(settings=Settings(app_env="test"))
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/does-not-exist")

    assert resp.status_code == 404
    assert resp.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    body = resp.json()
    assert body["code"] == "NOT_FOUND"
    assert body["status"] == 404
    assert body["type"] == "/problems/not-found"


async def test_domain_error_serializes_as_rfc9457_problem_json() -> None:
    app = create_app(settings=Settings(app_env="test"))

    @app.get("/_test/shop-pending")
    async def _shop_pending() -> None:
        raise ForbiddenError(
            "Shop S-031 is waiting for approval.",
            code="SHOP_NOT_APPROVED",
            title="Shop not approved",
        )

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/_test/shop-pending")

    assert resp.status_code == 403
    assert resp.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    assert resp.json() == {
        "type": "/problems/shop-not-approved",
        "title": "Shop not approved",
        "status": 403,
        "detail": "Shop S-031 is waiting for approval.",
        "code": "SHOP_NOT_APPROVED",
    }


def test_settings_use_decimal_for_money_and_weight_rules() -> None:
    settings = Settings(app_env="test")
    assert isinstance(settings.payout_tk_per_kg, Decimal)
    assert isinstance(settings.commission_tk_per_kg, Decimal)
    assert isinstance(settings.daily_cap_kg, Decimal)
    assert isinstance(settings.plausibility_min, Decimal)
    assert isinstance(settings.plausibility_max, Decimal)
    assert settings.payout_tk_per_kg == Decimal("12")
    assert settings.commission_tk_per_kg == Decimal("3")
    assert settings.daily_cap_kg == Decimal("15")


def test_domain_value_objects_reject_floats_and_negatives() -> None:
    assert str(Kg(Decimal("2.8"))) == "2.800"
    assert str(Taka(Decimal("34"))) == "34.00"
    with pytest.raises(TypeError):
        Kg(2.8)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Taka(Decimal("-1"))


def test_phone_masking_hides_middle_digits() -> None:
    assert mask_phone_text("Collector 01712344521 arrived") == "Collector 01712-••4521 arrived"
    assert mask_phone_text("+8801712344521") == "01712-••4521"
