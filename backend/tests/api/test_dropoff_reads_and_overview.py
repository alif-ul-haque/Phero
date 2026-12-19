"""API tests for BE-07: GET /dropoffs/{id}, GET /dropoffs, /admin/overview, and S3 TTL."""

from __future__ import annotations

import io
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image

from phero.application.ports.auth import UserRecord
from phero.application.ports.dropoff_queries import DetectionView
from phero.application.ports.dropoffs import BrandShareRecord, IntegrityCheckRecord
from phero.config import Settings
from phero.container import Container
from phero.domain.model.ledger import LedgerEvent
from phero.domain.values import (
    DropoffStatus,
    EprCategory,
    Kg,
    LedgerEventType,
    Taka,
    UserRole,
)
from phero.infrastructure.storage.s3 import S3ObjectStorage
from phero.presentation.errors import PROBLEM_JSON_MEDIA_TYPE
from phero.presentation.main import create_app
from tests.fakes.auth import DEMO_OTHER_SHOP_ID, FakeAuthRepository, FakePasswordHasher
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

BRAND_SUNSILK_ID = UUID("00000000-0000-4000-8000-00000000b001")


def _jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(20, 140, 100)).save(buf, format="JPEG")
    return buf.getvalue()


def _build_env() -> tuple[
    Container,
    FakeDropoffRepository,
    FakeDropoffQueryRepository,
    FakeLedgerRepository,
]:
    settings = Settings(app_env="test", sms_provider="console")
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
        brand_names={BRAND_SUNSILK_ID: "sunsilk"},
    )

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs_repo, ledger=ledger_repo, outbox=outbox_repo)

    pipeline = FakeDropoffPipeline(
        uow_factory=_uow_factory,
        telemetry_repo=telemetry,
        auto_complete=True,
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
    return container, dropoffs_repo, query_repo, ledger_repo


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


async def test_get_dropoff_detail_presigned_urls_and_cross_shop_404() -> None:
    container, dropoffs_repo, query_repo, ledger_repo = _build_env()
    app = create_app(settings=container.settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            shop_headers = await _otp_headers(client, "01711-000014")
            other_headers = await _otp_headers(client, "01711-000015")
            admin_hdrs = await _admin_headers(client)

            jpg = _jpeg_bytes()
            sub = await client.post(
                "/api/v1/dropoffs",
                headers=shop_headers,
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
            assert sub.status_code == 202
            dropoff_id = UUID(sub.json()["id"])

            # Attach detections, shares (brand + unattributed), checks, and ledger entry.
            query_repo.set_detections(
                dropoff_id,
                [
                    DetectionView(
                        cls="sachet_packet",
                        conf=0.94,
                        box=(0.12, 0.18, 0.19, 0.31),
                        brand="sunsilk",
                        brand_conf=0.93,
                        brand_source="classifier",
                    )
                ],
            )
            await dropoffs_repo.save_shares(
                dropoff_id,
                [
                    BrandShareRecord(
                        brand_id=BRAND_SUNSILK_ID,
                        sku_id=None,
                        epr_category=EprCategory.FLEXIBLE,
                        items=5,
                        share_pct=Decimal("70.00"),
                        kg=Kg(Decimal("1.960")),
                    ),
                    BrandShareRecord(
                        brand_id=None,
                        sku_id=None,
                        epr_category=EprCategory.FLEXIBLE,
                        items=2,
                        share_pct=Decimal("30.00"),
                        kg=Kg(Decimal("0.840")),
                    ),
                ],
            )
            await dropoffs_repo.save_checks(
                dropoff_id,
                [IntegrityCheckRecord(code="DUP_NEAR", result="pass", value=29, threshold=6)],
            )
            await ledger_repo.append(
                LedgerEvent(
                    event_type=LedgerEventType.DROPOFF_ACCEPTED,
                    entity_type="dropoff",
                    entity_id=dropoff_id,
                    payload={"dropoff_code": sub.json()["code"], "typed_kg": "2.800"},
                )
            )

            # Own shop reads full §7.3 detail with <=15-min presigned URLs.
            detail_resp = await client.get(f"/api/v1/dropoffs/{dropoff_id}", headers=shop_headers)
            assert detail_resp.status_code == 200
            detail = detail_resp.json()
            assert detail["typed_kg"] == "2.800"
            assert detail["collector"]["msisdn_masked"] == "01712-••4521"
            assert len(detail["images"]) == 2
            assert all("ttl=900" in img["url"] for img in detail["images"])
            assert detail["detections"][0]["brand"] == "sunsilk"
            assert {s["brand"] for s in detail["shares"]} == {"sunsilk", None}
            assert detail["checks"][0]["code"] == "DUP_NEAR"
            assert detail["payout"]["amount_bdt"] == "34.00"
            assert len(detail["ledger"]) == 1

            # Another shopkeeper gets 404 NOT_FOUND; admin gets 200 OK.
            other_resp = await client.get(f"/api/v1/dropoffs/{dropoff_id}", headers=other_headers)
            assert other_resp.status_code == 404
            assert other_resp.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
            assert other_resp.json()["code"] == "NOT_FOUND"

            admin_resp = await client.get(f"/api/v1/dropoffs/{dropoff_id}", headers=admin_hdrs)
            assert admin_resp.status_code == 200


async def test_list_dropoffs_filtering_pagination_and_admin_overview() -> None:
    container, dropoffs_repo, _query_repo, ledger_repo = _build_env()
    app = create_app(settings=container.settings, container=container)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            shop_headers = await _otp_headers(client, "01711-000014")
            admin_hdrs = await _admin_headers(client)
            jpg = _jpeg_bytes()

            # Create 1 pending shop for admin overview pending_shops count.
            await client.post(
                "/api/v1/shops",
                json={
                    "name": "Pending Corner",
                    "owner_name": "Pending Owner",
                    "phone": "01811-229988",
                    "thana": "Uttara",
                    "address": "Sector 7, Uttara",
                    "lat": 23.8759,
                    "lng": 90.3795,
                },
            )

            # Submit 2 drop-offs; flip the second to HELD.
            d1 = await client.post(
                "/api/v1/dropoffs",
                headers=shop_headers,
                data={
                    "collector_phone": "01712-344521",
                    "typed_kg": "2.500",
                    "reward": "bkash",
                    "idempotency_key": str(uuid4()),
                },
                files={
                    "mat_photo": ("mat.jpg", jpg, "image/jpeg"),
                    "scale_photo": ("scale.jpg", jpg, "image/jpeg"),
                },
            )
            d2 = await client.post(
                "/api/v1/dropoffs",
                headers=shop_headers,
                data={
                    "collector_phone": "01712-344521",
                    "typed_kg": "12.000",
                    "reward": "bkash",
                    "idempotency_key": str(uuid4()),
                },
                files={
                    "mat_photo": ("mat.jpg", jpg, "image/jpeg"),
                    "scale_photo": ("scale.jpg", jpg, "image/jpeg"),
                },
            )
            d2_id = UUID(d2.json()["id"])
            await dropoffs_repo.update_decision(
                d2_id,
                status=DropoffStatus.HELD,
                reasons=("OVER_DAILY_CAP",),
                decided_at=datetime.now(UTC),
                payout_bdt=Taka(Decimal("0.00")),
            )
            await ledger_repo.append(
                LedgerEvent(
                    event_type=LedgerEventType.DROPOFF_ACCEPTED,
                    entity_type="dropoff",
                    entity_id=UUID(d1.json()["id"]),
                    payload={"dropoff_code": d1.json()["code"], "typed_kg": "2.500"},
                )
            )

            # Pagination: limit=1 returns next_cursor="1".
            p1 = await client.get("/api/v1/dropoffs?limit=1", headers=shop_headers)
            assert p1.status_code == 200
            assert len(p1.json()["items"]) == 1
            assert p1.json()["next_cursor"] == "1"

            # Filter by status=held returns only d2.
            held_list = await client.get("/api/v1/dropoffs?status=held", headers=shop_headers)
            assert held_list.status_code == 200
            assert [item["id"] for item in held_list.json()["items"]] == [str(d2_id)]

            # Admin overview reflects pending_shops=1, held_reviews=1, verified_kg_today=2.500.
            forbidden_ov = await client.get("/api/v1/admin/overview", headers=shop_headers)
            assert forbidden_ov.status_code == 403
            ov = await client.get("/api/v1/admin/overview", headers=admin_hdrs)
            assert ov.status_code == 200
            body = ov.json()
            assert body["pending_shops"] == 1
            assert body["held_reviews"] == 1
            assert body["payout_failures"] == 0
            assert body["verified_kg_today"] == "2.500"
            assert body["latest_ledger"]["seq"] == 1


async def test_s3_object_storage_enforces_15_minute_presign_ttl() -> None:
    s3 = S3ObjectStorage(
        endpoint_url="http://localhost:9000",
        bucket="phero-photos",
        access_key="minioadmin",
        secret_key="minioadmin",
        link_secret="s" * 32,
    )
    with pytest.raises(ValueError, match="900"):
        await s3.presign_get("dropoffs/1/mat_0.jpg", ttl_s=901)
