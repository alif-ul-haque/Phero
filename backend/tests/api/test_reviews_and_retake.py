"""API tests for BE-08: admin review queue/decisions (AT-04/05) and shop retakes (AT-06)."""

from __future__ import annotations

import io
from datetime import UTC, datetime
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from PIL import Image

from phero.application.ports.auth import UserRecord
from phero.config import Settings
from phero.container import Container
from phero.domain.values import DropoffStatus, UserRole
from phero.presentation.errors import PROBLEM_JSON_MEDIA_TYPE
from phero.presentation.main import create_app
from tests.fakes.auth import (
    DEMO_ADMIN_USER_ID,
    DEMO_OTHER_SHOP_ID,
    FakeAuthRepository,
    FakePasswordHasher,
)
from tests.fakes.dropoff_queries import FakeDropoffQueryRepository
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


def _jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(40, 110, 90)).save(buf, format="JPEG")
    return buf.getvalue()


def _build_env() -> tuple[
    Container,
    FakeDropoffRepository,
    FakeDropoffPipeline,
    FakeObjectStorage,
]:
    settings = Settings(app_env="test", sms_provider="console", max_retakes=2)
    dropoffs_repo = FakeDropoffRepository()
    ledger_repo = FakeLedgerRepository()
    outbox_repo = FakeOutboxRepository()
    shops_repo = FakeShopRepository.with_demo_shop()
    collectors_repo = FakeCollectorRepository.with_demo_collector()
    storage = FakeObjectStorage()
    telemetry = FakeAgentTelemetryRepository()
    query_repo = FakeDropoffQueryRepository(
        dropoffs=dropoffs_repo,
        shops=shops_repo,
        collectors=collectors_repo,
        ledger=ledger_repo,
    )

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs_repo, ledger=ledger_repo, outbox=outbox_repo)

    pipeline = FakeDropoffPipeline(
        uow_factory=_uow_factory,
        telemetry_repo=telemetry,
        auto_complete=False,
    )
    auth_repo = FakeAuthRepository.with_demo_users()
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
        shop_repo=shops_repo,
        collector_repo=collectors_repo,
        company_repo=FakeCompanyRepository.with_demo_company(),
        dropoff_query_repo=query_repo,
        uow_factory=_uow_factory,
        telemetry_repo=telemetry,
        storage=storage,
        pipeline=pipeline,
        password_hasher=FakePasswordHasher(),
        sms_sender=FakeSmsSender(),
    )
    return container, dropoffs_repo, pipeline, storage


async def _otp_headers(client: AsyncClient, phone: str) -> dict[str, str]:
    req = await client.post("/api/v1/auth/otp/request", json={"phone": phone})
    code = req.json()["simulated_code"]
    ver = await client.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": code})
    return {"Authorization": f"Bearer {ver.json()['access_token']}"}


async def _admin_headers(client: AsyncClient) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@phero.example", "password": "phero-admin"},
    )
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _submit_dropoff(client: AsyncClient, headers: dict[str, str]) -> UUID:
    jpg = _jpeg_bytes()
    resp = await client.post(
        "/api/v1/dropoffs",
        headers=headers,
        data={
            "collector_phone": "01712-344521",
            "typed_kg": "2.800",
            "reward": "bkash",
            "idempotency_key": str(uuid4()),
        },
        files={
            "mat_photo": ("mat.jpg", jpg, "image/jpeg"),
            "scale_photo": ("scale.jpg", jpg, "image/jpeg"),
        },
    )
    assert resp.status_code == 202
    return UUID(resp.json()["id"])


async def test_admin_review_queue_approve_reject_and_conflict_at04_at05() -> None:
    container, dropoffs_repo, pipeline, _storage = _build_env()
    app = create_app(settings=container.settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            shop_headers = await _otp_headers(client, "01711-000014")
            admin_hdrs = await _admin_headers(client)

            d1 = await _submit_dropoff(client, shop_headers)
            d2 = await _submit_dropoff(client, shop_headers)
            await dropoffs_repo.update_decision(
                d1,
                status=DropoffStatus.HELD,
                reasons=("WEIGHT_IMPLAUSIBLE",),
                decided_at=datetime.now(UTC),
            )
            await dropoffs_repo.update_decision(
                d2,
                status=DropoffStatus.HELD,
                reasons=("OVER_DAILY_CAP",),
                decided_at=datetime.now(UTC),
            )

            # Non-admin cannot view review queue.
            forbid = await client.get("/api/v1/admin/reviews", headers=shop_headers)
            assert forbid.status_code == 403

            # Admin queue lists both held drop-offs with presigned photo URLs.
            q_resp = await client.get("/api/v1/admin/reviews", headers=admin_hdrs)
            assert q_resp.status_code == 200
            items = q_resp.json()["items"]
            assert [item["id"] for item in items] == [str(d1), str(d2)]
            assert all("ttl=900" in img["url"] for img in items[0]["images"])

            # AT-04: Approve d1 -> 200 approved, persisted review, pipeline.resume called.
            approve_resp = await client.post(
                f"/api/v1/admin/reviews/{d1}",
                headers=admin_hdrs,
                json={"decision": "approve", "note": "Wet sachets, weight fine"},
            )
            assert approve_resp.status_code == 200
            assert approve_resp.json() == {"status": "approved"}
            assert dropoffs_repo.get_review(d1) is not None
            assert pipeline.resumed_calls[0] == (
                d1,
                {
                    "decision": "approve",
                    "reviewer_id": str(DEMO_ADMIN_USER_ID),
                    "note": "Wet sachets, weight fine",
                },
            )

            # Duplicate review on already-approved drop-off returns 409 DROPOFF_NOT_HELD.
            dup_resp = await client.post(
                f"/api/v1/admin/reviews/{d1}",
                headers=admin_hdrs,
                json={"decision": "reject", "note": "Too late"},
            )
            assert dup_resp.status_code == 409
            assert dup_resp.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
            assert dup_resp.json()["code"] == "DROPOFF_NOT_HELD"

            # AT-05: Reject d2 -> 200 rejected, pipeline.resume called with reject.
            reject_resp = await client.post(
                f"/api/v1/admin/reviews/{d2}",
                headers=admin_hdrs,
                json={"decision": "reject", "note": "Weight inflated"},
            )
            assert reject_resp.status_code == 200
            assert reject_resp.json() == {"status": "rejected"}
            assert pipeline.resumed_calls[1][0] == d2
            assert pipeline.resumed_calls[1][1]["decision"] == "reject"


async def test_shop_retake_limit_cross_shop_404_and_resume_at06() -> None:
    container, dropoffs_repo, pipeline, storage = _build_env()
    app = create_app(settings=container.settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            shop_headers = await _otp_headers(client, "01711-000014")
            other_headers = await _otp_headers(client, "01711-000015")
            jpg = _jpeg_bytes()

            dropoff_id = await _submit_dropoff(client, shop_headers)

            # Retake while status is 'received' (not retake_requested) -> 409.
            not_req = await client.post(
                f"/api/v1/dropoffs/{dropoff_id}/retake",
                headers=shop_headers,
                files={"mat_photo": ("mat.jpg", jpg, "image/jpeg")},
            )
            assert not_req.status_code == 409
            assert not_req.json()["code"] == "RETAKE_NOT_REQUESTED"

            # Put drop-off into retake_requested; another shop gets 404 NOT_FOUND.
            await dropoffs_repo.update_decision(
                dropoff_id,
                status=DropoffStatus.RETAKE_REQUESTED,
                reasons=("QUALITY_BLUR",),
                decided_at=datetime.now(UTC),
            )
            other_shop = await client.post(
                f"/api/v1/dropoffs/{dropoff_id}/retake",
                headers=other_headers,
                files={"mat_photo": ("mat.jpg", jpg, "image/jpeg")},
            )
            assert other_shop.status_code == 404
            assert other_shop.json()["code"] == "NOT_FOUND"

            # Retake #1 succeeds -> 202, mat_1.jpg stored, pipeline resumed.
            r1 = await client.post(
                f"/api/v1/dropoffs/{dropoff_id}/retake",
                headers=shop_headers,
                files={"mat_photo": ("mat1.jpg", jpg, "image/jpeg")},
            )
            assert r1.status_code == 202
            assert r1.json()["status"] == "processing"
            assert await storage.get(f"dropoffs/{dropoff_id}/mat_1.jpg")
            assert pipeline.resumed_calls[0][1]["attempt"] == 1

            # Graph asks for a 2nd retake -> succeeds (retakes becomes 2).
            await dropoffs_repo.update_decision(
                dropoff_id,
                status=DropoffStatus.RETAKE_REQUESTED,
                reasons=("QUALITY_DARK",),
                decided_at=datetime.now(UTC),
            )
            r2 = await client.post(
                f"/api/v1/dropoffs/{dropoff_id}/retake",
                headers=shop_headers,
                files={"mat_photo": ("mat2.jpg", jpg, "image/jpeg")},
            )
            assert r2.status_code == 202
            assert pipeline.resumed_calls[1][1]["attempt"] == 2

            # 3rd retake exceeds MAX_RETAKES=2 (AT-06 / BR-09) -> 409 RETAKES_EXHAUSTED.
            await dropoffs_repo.update_decision(
                dropoff_id,
                status=DropoffStatus.RETAKE_REQUESTED,
                reasons=("QUALITY_BLUR",),
                decided_at=datetime.now(UTC),
            )
            r3 = await client.post(
                f"/api/v1/dropoffs/{dropoff_id}/retake",
                headers=shop_headers,
                files={"mat_photo": ("mat3.jpg", jpg, "image/jpeg")},
            )
            assert r3.status_code == 409
            assert r3.json()["code"] == "RETAKES_EXHAUSTED"
