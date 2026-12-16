"""API tests for BE-05: POST /api/v1/dropoffs, Pillow sanitization, idempotency, and SSE."""

from __future__ import annotations

import io
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from PIL import Image

from phero.application.ports.auth import UserRecord
from phero.config import Settings
from phero.container import Container
from phero.domain.values import UserRole
from phero.presentation.errors import PROBLEM_JSON_MEDIA_TYPE
from phero.presentation.main import create_app
from tests.fakes.auth import DEMO_OTHER_SHOP_ID, FakeAuthRepository, FakePasswordHasher
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.network import (
    FakeCollectorRepository,
    FakeCompanyRepository,
    FakeShopRepository,
)
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.pipeline import FakeAgentTelemetryRepository, FakeDropoffPipeline
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage
from tests.fakes.uow import FakeUnitOfWork


def _make_jpeg_bytes(*, with_exif: bool = False) -> bytes:
    img = Image.new("RGB", (64, 48), color=(30, 120, 80))
    buf = io.BytesIO()
    if with_exif:
        exif = img.getexif()
        exif[0x010F] = "TestCameraMake"
        img.save(buf, format="JPEG", exif=exif)
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_png_bytes() -> bytes:
    img = Image.new("RGBA", (32, 32), color=(200, 50, 50, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _build_env() -> tuple[
    Container,
    FakeDropoffRepository,
    FakeObjectStorage,
    FakeDropoffPipeline,
]:
    settings = Settings(app_env="test", sms_provider="console")
    dropoffs_repo = FakeDropoffRepository()
    ledger_repo = FakeLedgerRepository()
    outbox_repo = FakeOutboxRepository()
    storage = FakeObjectStorage()
    telemetry = FakeAgentTelemetryRepository()

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs_repo, ledger=ledger_repo, outbox=outbox_repo)

    pipeline = FakeDropoffPipeline(
        uow_factory=_uow_factory,
        telemetry_repo=telemetry,
        auto_complete=True,
    )
    auth_repo = FakeAuthRepository.with_demo_users()
    # Add a second shopkeeper for cross-shop 404 isolation testing on SSE.
    auth_repo.add_user(
        UserRecord(
            id=UUID("00000000-0000-4000-8000-000000000099"),
            role=UserRole.SHOPKEEPER,
            display_name="Other Shopkeeper",
            phone="+8801711000015",
            email=None,
            password_hash=None,
            company_id=None,
        ),
        shop_id=DEMO_OTHER_SHOP_ID,
    )
    container = Container.from_settings(
        settings,
        auth_repo=auth_repo,
        shop_repo=FakeShopRepository.with_demo_shop(),
        collector_repo=FakeCollectorRepository.with_demo_collector(),
        company_repo=FakeCompanyRepository.with_demo_company(),
        uow_factory=_uow_factory,
        telemetry_repo=telemetry,
        storage=storage,
        pipeline=pipeline,
        password_hasher=FakePasswordHasher(),
        sms_sender=FakeSmsSender(),
        sse_poll_interval_s=0.01,
        sse_max_polls=10,
    )
    return container, dropoffs_repo, storage, pipeline


async def _otp_headers(client: AsyncClient, phone: str) -> dict[str, str]:
    req = await client.post("/api/v1/auth/otp/request", json={"phone": phone})
    assert req.status_code == 200
    code = req.json()["simulated_code"]
    ver = await client.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": code})
    assert ver.status_code == 200
    return {"Authorization": f"Bearer {ver.json()['access_token']}"}


async def test_submit_dropoff_sanitizes_exif_enforces_idempotency_and_streams_sse() -> None:
    container, dropoffs_repo, storage, pipeline = _build_env()
    app = create_app(settings=container.settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            shop_headers = await _otp_headers(client, "01711-000014")
            other_shop_headers = await _otp_headers(client, "01711-000015")

            idem_key = str(uuid4())
            mat_with_exif = _make_jpeg_bytes(with_exif=True)
            scale_png = _make_png_bytes()

            resp = await client.post(
                "/api/v1/dropoffs",
                headers=shop_headers,
                data={
                    "collector_phone": "01712-344521",
                    "typed_kg": "2.800",
                    "reward": "bkash",
                    "idempotency_key": idem_key,
                    "gps_lat": "23.8069",
                    "gps_lng": "90.3687",
                },
                files={
                    "mat_photo": ("mat.jpg", mat_with_exif, "image/jpeg"),
                    "scale_photo": ("scale.png", scale_png, "image/png"),
                },
            )
            assert resp.status_code == 202
            body = resp.json()
            dropoff_id = UUID(body["id"])
            assert body["events_url"] == f"/api/v1/dropoffs/{dropoff_id}/events"
            assert len(pipeline.started_ids) == 1

            # Verify stored photos were re-encoded and EXIF metadata was stripped (NFR-SEC-04).
            stored_images = dropoffs_repo.get_images(dropoff_id)
            assert len(stored_images) == 2
            mat_meta = next(img for img in stored_images if img.kind == "mat")
            assert len(mat_meta.sha256) == 64
            stored_mat_bytes = await storage.get(mat_meta.storage_key)
            with Image.open(io.BytesIO(stored_mat_bytes)) as sanitized:
                assert sanitized.format == "JPEG"
                assert len(sanitized.getexif()) == 0

            # AT-07: Resubmitting with the same idempotency_key returns original without re-running.
            retry = await client.post(
                "/api/v1/dropoffs",
                headers=shop_headers,
                data={
                    "collector_phone": "01712-344521",
                    "typed_kg": "2.800",
                    "reward": "bkash",
                    "idempotency_key": idem_key,
                },
                files={
                    "mat_photo": ("mat.jpg", mat_with_exif, "image/jpeg"),
                    "scale_photo": ("scale.png", scale_png, "image/png"),
                },
            )
            assert retry.status_code == 202
            assert retry.json()["id"] == body["id"]
            assert retry.json()["code"] == body["code"]
            assert len(pipeline.started_ids) == 1

            # FR-DROP-06: Live SSE streams real agent_steps, decision, payout, and done.
            sse_resp = await client.get(body["events_url"], headers=shop_headers)
            assert sse_resp.status_code == 200
            assert sse_resp.headers["content-type"].startswith("text/event-stream")
            assert "event: step" in sse_resp.text
            assert '"node": "detect"' in sse_resp.text
            assert "event: decision" in sse_resp.text
            assert "event: payout" in sse_resp.text
            assert "event: done" in sse_resp.text

            # Another shopkeeper asking for this drop-off's SSE stream gets 404 (FR-AUTH-04).
            other_sse = await client.get(body["events_url"], headers=other_shop_headers)
            assert other_sse.status_code == 404
            assert other_sse.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
            assert other_sse.json()["code"] == "NOT_FOUND"


async def test_submit_dropoff_rejects_invalid_image_oversize_and_unknown_collector() -> None:
    container, _dropoffs, _storage, pipeline = _build_env()
    app = create_app(settings=container.settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            shop_headers = await _otp_headers(client, "01711-000014")
            good_jpg = _make_jpeg_bytes()

            # Non-image file -> 422 INVALID_IMAGE (FR-DROP-04, NFR-SEC-04).
            bad_img = await client.post(
                "/api/v1/dropoffs",
                headers=shop_headers,
                data={
                    "collector_phone": "01712-344521",
                    "typed_kg": "2.800",
                    "reward": "bkash",
                    "idempotency_key": str(uuid4()),
                },
                files={
                    "mat_photo": ("mat.jpg", b"not-a-real-image", "image/jpeg"),
                    "scale_photo": ("scale.jpg", good_jpg, "image/jpeg"),
                },
            )
            assert bad_img.status_code == 422
            assert bad_img.json()["code"] == "INVALID_IMAGE"

            # File > 8 MB -> 413 PAYLOAD_TOO_LARGE (FR-DROP-04, buildplan §7.4).
            oversize_bytes = b"\xff" * (8 * 1024 * 1024 + 10)
            too_big = await client.post(
                "/api/v1/dropoffs",
                headers=shop_headers,
                data={
                    "collector_phone": "01712-344521",
                    "typed_kg": "2.800",
                    "reward": "bkash",
                    "idempotency_key": str(uuid4()),
                },
                files={
                    "mat_photo": ("huge.jpg", oversize_bytes, "image/jpeg"),
                    "scale_photo": ("scale.jpg", good_jpg, "image/jpeg"),
                },
            )
            assert too_big.status_code == 413
            assert too_big.json()["code"] == "PAYLOAD_TOO_LARGE"

            # Unregistered collector -> 404 COLLECTOR_NOT_FOUND.
            missing_col = await client.post(
                "/api/v1/dropoffs",
                headers=shop_headers,
                data={
                    "collector_phone": "01899-000099",
                    "typed_kg": "2.800",
                    "reward": "bkash",
                    "idempotency_key": str(uuid4()),
                },
                files={
                    "mat_photo": ("mat.jpg", good_jpg, "image/jpeg"),
                    "scale_photo": ("scale.jpg", good_jpg, "image/jpeg"),
                },
            )
            assert missing_col.status_code == 404
            assert missing_col.json()["code"] == "COLLECTOR_NOT_FOUND"
            assert len(pipeline.started_ids) == 0
