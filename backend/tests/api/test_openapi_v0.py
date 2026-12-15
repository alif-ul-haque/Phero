"""OpenAPI v0 contract and P0 stub endpoint smoke tests (buildplan §7.2–§7.5)."""

from __future__ import annotations

from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from phero.config import Settings
from phero.container import Container
from phero.presentation.main import create_app
from tests.fakes.auth import FakeAuthRepository, FakePasswordHasher
from tests.fakes.sms import FakeSmsSender

EXPECTED_P0_OPERATIONS: set[tuple[str, str]] = {
    ("get", "/healthz"),
    ("get", "/readyz"),
    ("post", "/api/v1/auth/otp/request"),
    ("post", "/api/v1/auth/otp/verify"),
    ("post", "/api/v1/auth/login"),
    ("get", "/api/v1/me"),
    ("post", "/api/v1/shops"),
    ("get", "/api/v1/shops/me"),
    ("get", "/api/v1/collectors"),
    ("post", "/api/v1/collectors"),
    ("post", "/api/v1/dropoffs"),
    ("get", "/api/v1/dropoffs/{dropoff_id}/events"),
    ("get", "/api/v1/dropoffs/{dropoff_id}"),
    ("get", "/api/v1/dropoffs"),
    ("post", "/api/v1/dropoffs/{dropoff_id}/retake"),
    ("get", "/api/v1/admin/overview"),
    ("get", "/api/v1/admin/shops"),
    ("post", "/api/v1/admin/shops/{shop_id}/decision"),
    ("get", "/api/v1/admin/reviews"),
    ("post", "/api/v1/admin/reviews/{dropoff_id}"),
    ("post", "/api/v1/admin/companies"),
    ("post", "/api/v1/admin/brand-users"),
    ("get", "/api/v1/ledger"),
    ("get", "/api/v1/ledger/verify"),
    ("get", "/api/v1/brand/progress"),
    ("get", "/api/v1/brand/trend"),
    ("get", "/api/v1/brand/shops"),
    ("get", "/api/v1/brand/skus"),
    ("get", "/api/v1/brand/report.pdf"),
    ("get", "/api/v1/brand/report.csv"),
    ("get", "/api/v1/brand/share-links"),
    ("post", "/api/v1/brand/share-links"),
    ("delete", "/api/v1/brand/share-links/{link_id}"),
    ("get", "/api/v1/audit/{token}"),
    ("get", "/api/v1/audit/{token}/dropoffs/{dropoff_id}"),
}


async def test_openapi_v0_exposes_all_p0_paths_and_decimal_string_schemas() -> None:
    app = create_app(settings=Settings(app_env="test"))
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/openapi.json")

    assert resp.status_code == 200
    spec = resp.json()
    actual_operations: set[tuple[str, str]] = {
        (method.lower(), path)
        for path, methods in spec["paths"].items()
        for method in methods
        if method.lower() in {"get", "post", "put", "patch", "delete"}
    }
    missing = EXPECTED_P0_OPERATIONS - actual_operations
    assert not missing, f"Missing P0 operations in OpenAPI v0: {sorted(missing)}"

    schemas = spec["components"]["schemas"]
    assert "ProblemDetail" in schemas
    assert schemas["DropoffDetailResponse"]["properties"]["typed_kg"]["type"] == "string"
    assert schemas["PayoutInfo"]["properties"]["amount_bdt"]["type"] == "string"


async def test_stub_auth_and_dropoff_flow() -> None:
    settings = Settings(app_env="test", sms_provider="console")
    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        password_hasher=FakePasswordHasher(),
        sms_sender=FakeSmsSender(),
    )
    app = create_app(settings=settings, container=container)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            otp_resp = await client.post(
                "/api/v1/auth/otp/request",
                json={"phone": "01711000014"},
            )
            assert otp_resp.status_code == 200
            assert otp_resp.json()["simulated"] is True
            code = otp_resp.json()["simulated_code"]

            verify_resp = await client.post(
                "/api/v1/auth/otp/verify",
                json={"phone": "01711000014", "code": code},
            )
            assert verify_resp.status_code == 200
            token = verify_resp.json()["access_token"]

            headers = {"Authorization": f"Bearer {token}"}
            submit_resp = await client.post(
                "/api/v1/dropoffs",
                headers=headers,
                data={
                    "collector_phone": "01712344521",
                    "typed_kg": "2.800",
                    "reward": "bkash",
                    "idempotency_key": str(uuid4()),
                },
                files={
                    "mat_photo": ("mat.jpg", b"fake-jpeg-bytes", "image/jpeg"),
                    "scale_photo": ("scale.jpg", b"fake-jpeg-bytes", "image/jpeg"),
                },
            )
            assert submit_resp.status_code == 202
            accepted = submit_resp.json()
            assert accepted["status"] == "processing"
            assert accepted["events_url"].endswith("/events")

            sse_resp = await client.get(accepted["events_url"], headers=headers)
            assert sse_resp.status_code == 200
            assert sse_resp.headers["content-type"].startswith("text/event-stream")
            assert "event: step" in sse_resp.text
            assert "event: done" in sse_resp.text

            detail_resp = await client.get(f"/api/v1/dropoffs/{accepted['id']}", headers=headers)
            assert detail_resp.status_code == 200
            detail = detail_resp.json()
            assert detail["typed_kg"] == "2.800"
            assert detail["payout"]["amount_bdt"] == "34.00"


async def test_stub_brand_progress_reports_and_ledger_verify() -> None:
    app = create_app(settings=Settings(app_env="test"))
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            progress_resp = await client.get("/api/v1/brand/progress?year=1")
            assert progress_resp.status_code == 200
            categories = {c["category"] for c in progress_resp.json()["categories"]}
            assert categories == {"rigid", "flexible", "eps", "single_use", "other"}

            pdf_resp = await client.get("/api/v1/brand/report.pdf?year=1")
            assert pdf_resp.status_code == 200
            assert pdf_resp.headers["content-type"] == "application/pdf"

            csv_resp = await client.get("/api/v1/brand/report.csv?year=1")
            assert csv_resp.status_code == 200
            assert csv_resp.headers["content-type"].startswith("text/csv")

            verify_resp = await client.get("/api/v1/ledger/verify")
            assert verify_resp.status_code == 200
            assert verify_resp.json()["ok"] is True

            revoke_resp = await client.delete(f"/api/v1/brand/share-links/{uuid4()}")
            assert revoke_resp.status_code == 204
