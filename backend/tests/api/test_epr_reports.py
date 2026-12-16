"""API & acceptance tests for BE-13: EPR compliance report PDF & CSV (FR-EPR-04, AT-09/11)."""

from __future__ import annotations

import csv
import hashlib
import io
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from phero.application.ports.brand_queries import BrandQueryRepository
from phero.application.ports.dropoffs import BrandShareRecord, DropoffRecord
from phero.application.ports.network import CompanyRecord
from phero.application.ports.reports import EprReportPdfRenderer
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
)
from phero.infrastructure.auth import PyJwtTokenService
from phero.infrastructure.db.repositories.brand_queries import SqlAlchemyBrandQueryRepository
from phero.infrastructure.reports import FpdfEprReportPdfRenderer
from phero.presentation.main import create_app
from tests.fakes.auth import (
    DEMO_COMPANY_B_ID,
    DEMO_SHOP_ID,
    FakeAuthRepository,
    FakePasswordHasher,
)
from tests.fakes.brand_queries import (
    DEMO_BRAND_PRAN_ID,
    DEMO_BRAND_SUNSILK_ID,
    DEMO_SKU_PRAN_ID,
    DEMO_SKU_SUNSILK_ID,
    FakeBrandQueryRepository,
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
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage
from tests.fakes.uow import FakeUnitOfWork

_NOW = datetime(2026, 12, 16, 11, 0, 0, tzinfo=UTC)


async def _build_report_app() -> tuple[FastAPI, FakeDropoffRepository, FakeLedgerRepository]:
    settings = Settings(app_env="test", sms_provider="console")
    companies = FakeCompanyRepository.with_demo_company()
    await companies.add_company(
        CompanyRecord(
            id=DEMO_COMPANY_B_ID,
            name="Chittagong Plastics Ltd",
            kind=CompanyKind.PRODUCER,
            created_at=_NOW,
        )
    )
    shops = FakeShopRepository.with_demo_shop()
    dropoffs = FakeDropoffRepository(shops=shops)
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    brand_queries = FakeBrandQueryRepository.with_demo_catalog(
        companies=companies,
        shops=shops,
        dropoffs=dropoffs,
        ledger=ledger,
    )

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox)

    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        shop_repo=shops,
        collector_repo=FakeCollectorRepository.with_demo_collector(),
        company_repo=companies,
        brand_query_repo=brand_queries,
        uow_factory=_uow_factory,
        storage=FakeObjectStorage(),
        password_hasher=FakePasswordHasher(),
        token_service=PyJwtTokenService(secret=settings.jwt_secret),
        sms_sender=FakeSmsSender(),
        clock=lambda: _NOW,
    )
    return create_app(settings=settings, container=container), dropoffs, ledger


async def _seed_verified_and_held_data(
    dropoffs: FakeDropoffRepository,
    ledger: FakeLedgerRepository,
) -> tuple[UUID, int]:
    paid_id = uuid4()
    await dropoffs.add(
        DropoffRecord(
            id=paid_id,
            code="D-5001",
            shop_id=DEMO_SHOP_ID,
            collector_id=DEMO_COLLECTOR_ID,
            typed_kg=Kg(Decimal("750.000")),
            all_items_on_mat=False,
            reward=RewardType.BKASH,
            status=DropoffStatus.PAID,
            idempotency_key="idem:D-5001",
            received_at=_NOW,
            decided_at=_NOW,
        )
    )
    await dropoffs.save_shares(
        paid_id,
        [
            BrandShareRecord(
                brand_id=DEMO_BRAND_SUNSILK_ID,
                sku_id=DEMO_SKU_SUNSILK_ID,
                epr_category=EprCategory.FLEXIBLE,
                items=240,
                share_pct=Decimal("80.00"),
                kg=Kg(Decimal("600.000")),
            ),
            BrandShareRecord(
                brand_id=DEMO_BRAND_PRAN_ID,
                sku_id=DEMO_SKU_PRAN_ID,
                epr_category=EprCategory.RIGID,
                items=35,
                share_pct=Decimal("13.33"),
                kg=Kg(Decimal("100.000")),
            ),
            BrandShareRecord(
                brand_id=None,
                sku_id=None,
                epr_category=EprCategory.FLEXIBLE,
                items=12,
                share_pct=Decimal("6.67"),
                kg=Kg(Decimal("50.000")),
            ),
        ],
    )
    entry = await ledger.append(
        LedgerEvent(
            event_type=LedgerEventType.DROPOFF_ACCEPTED,
            entity_type="dropoff",
            entity_id=paid_id,
            payload={"dropoff_code": "D-5001", "typed_kg": "750.000"},
        )
    )

    # Held drop-off must never enter CSV/PDF totals.
    held_id = uuid4()
    await dropoffs.add(
        DropoffRecord(
            id=held_id,
            code="D-5002",
            shop_id=DEMO_SHOP_ID,
            collector_id=DEMO_COLLECTOR_ID,
            typed_kg=Kg(Decimal("900.000")),
            all_items_on_mat=False,
            reward=RewardType.BKASH,
            status=DropoffStatus.HELD,
            idempotency_key="idem:D-5002",
            received_at=_NOW,
            decided_at=_NOW,
        )
    )
    await dropoffs.save_shares(
        held_id,
        [
            BrandShareRecord(
                brand_id=DEMO_BRAND_SUNSILK_ID,
                sku_id=DEMO_SKU_SUNSILK_ID,
                epr_category=EprCategory.FLEXIBLE,
                items=400,
                share_pct=Decimal("100.00"),
                kg=Kg(Decimal("900.000")),
            )
        ],
    )
    return paid_id, entry.seq


async def _login_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def test_epr_report_csv_matches_sql_recomputation_and_resolves_ledger_at09() -> None:
    app, dropoffs, ledger = await _build_report_app()
    _paid_id, expected_seq = await _seed_verified_and_held_data(dropoffs, ledger)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = await _login_headers(client, "brand@shonali.example", "shonali2026")
            resp = await client.get("/api/v1/brand/report.csv?year=1", headers=headers)
            assert resp.status_code == 200
            assert resp.headers["content-type"].startswith("text/csv")
            assert resp.headers["x-report-sha256"] == hashlib.sha256(resp.content).hexdigest()
            assert resp.headers["x-ledger-latest-seq"] == str(expected_seq)

            # Parse UTF-8 BOM CSV and verify every figure against independent calculation.
            text = resp.content.decode("utf-8-sig")
            rows = list(csv.DictReader(io.StringIO(text)))
            assert len(rows) == 5
            by_cat = {r["epr_category"]: r for r in rows}

            assert by_cat["flexible"]["placed_on_market_kg"] == "20000.000"
            assert by_cat["flexible"]["target_kg"] == "3000.000"
            assert by_cat["flexible"]["collected_kg"] == "600.000"
            assert by_cat["flexible"]["progress_pct"] == "20.0"
            assert by_cat["flexible"]["unattributed_kg"] == "50.000"
            assert by_cat["flexible"]["ledger_verified"] == "true"
            assert by_cat["flexible"]["ledger_latest_seq"] == str(expected_seq)
            assert str(expected_seq) in by_cat["flexible"]["ledger_entry_seqs"].split(";")

            assert by_cat["rigid"]["collected_kg"] == "100.000"
            assert by_cat["eps"]["collected_kg"] == "0.000"

            # Verify ledger reference resolves cleanly through the public ledger verifier.
            verify_resp = await client.get(
                f"/api/v1/ledger/verify?from_seq=1&to_seq={expected_seq}"
            )
            assert verify_resp.status_code == 200
            assert verify_resp.json()["ok"] is True
            assert verify_resp.json()["latest_hash"] == resp.headers["x-ledger-latest-hash"]


async def test_epr_report_pdf_renders_valid_document_with_sha256_and_ledger_headers_at09() -> None:
    app, dropoffs, ledger = await _build_report_app()
    _paid_id, expected_seq = await _seed_verified_and_held_data(dropoffs, ledger)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = await _login_headers(client, "brand@shonali.example", "shonali2026")
            resp = await client.get("/api/v1/brand/report.pdf?year=1", headers=headers)

            assert resp.status_code == 200
            assert resp.headers["content-type"] == "application/pdf"
            assert 'filename="phero-epr-year-1.pdf"' in resp.headers["content-disposition"]
            assert resp.headers["x-report-sha256"] == hashlib.sha256(resp.content).hexdigest()
            assert resp.headers["x-ledger-latest-seq"] == str(expected_seq)
            assert resp.content.startswith(b"%PDF-")
            assert b"%%EOF" in resp.content
            assert len(resp.content) > 1000


async def test_epr_reports_enforce_cross_tenant_404_and_rbac_at11() -> None:
    app, _dropoffs, _ledger = await _build_report_app()

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Unauthenticated -> 401.
            assert (await client.get("/api/v1/brand/report.pdf?year=1")).status_code == 401
            assert (await client.get("/api/v1/brand/report.csv?year=1")).status_code == 401

            # Brand A asking for Brand B's report -> 404 problem+json (AT-11).
            brand_a_headers = await _login_headers(client, "brand@shonali.example", "shonali2026")
            pdf_cross = await client.get(
                f"/api/v1/brand/report.pdf?year=1&company_id={DEMO_COMPANY_B_ID}",
                headers=brand_a_headers,
            )
            assert pdf_cross.status_code == 404
            assert pdf_cross.headers["content-type"].startswith("application/problem+json")

            csv_cross = await client.get(
                f"/api/v1/brand/report.csv?year=1&company_id={DEMO_COMPANY_B_ID}",
                headers=brand_a_headers,
            )
            assert csv_cross.status_code == 404
            assert csv_cross.headers["content-type"].startswith("application/problem+json")

            # Shopkeeper -> 403.
            otp_resp = await client.post("/api/v1/auth/otp/request", json={"phone": "01711000014"})
            verify_resp = await client.post(
                "/api/v1/auth/otp/verify",
                json={"phone": "01711000014", "code": otp_resp.json()["simulated_code"]},
            )
            shop_headers = {"Authorization": f"Bearer {verify_resp.json()['access_token']}"}
            shop_pdf = await client.get("/api/v1/brand/report.pdf?year=1", headers=shop_headers)
            assert shop_pdf.status_code == 403


def test_fpdf_renderer_and_brand_query_repo_conform_to_protocols() -> None:
    def _check(
        renderer: FpdfEprReportPdfRenderer,
        repo: SqlAlchemyBrandQueryRepository,
    ) -> tuple[EprReportPdfRenderer, BrandQueryRepository]:
        return renderer, repo

    assert callable(_check)
