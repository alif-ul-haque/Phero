"""OpenAPI v1 completeness, Decimal-string, auth-guard, and Hypothesis contract tests (BE-17)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from hypothesis import given, settings
from hypothesis import strategies as st

from phero.config import Settings
from phero.container import Container
from phero.presentation.export_openapi import build_openapi_schema
from phero.presentation.export_openapi import main as export_main
from phero.presentation.main import create_app
from tests.fakes.auth import FakeAuthRepository, FakePasswordHasher
from tests.fakes.brand_queries import FakeBrandQueryRepository
from tests.fakes.dropoff_queries import FakeDropoffQueryRepository
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.logistics import FakeLogisticsQueryRepository, FakePickupRepository
from tests.fakes.network import (
    FakeCollectorRepository,
    FakeCompanyRepository,
    FakeShopRepository,
)
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.passport import FakePassportQueryRepository
from tests.fakes.pipeline import FakeAgentTelemetryRepository, FakeDropoffPipeline
from tests.fakes.share_links import FakeShareLinkRepository
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage
from tests.fakes.uow import FakeUnitOfWork

EXPECTED_ALL_OPERATIONS: set[tuple[str, str]] = {
    # Health
    ("get", "/healthz"),
    ("get", "/readyz"),
    # Auth (BE-03)
    ("post", "/api/v1/auth/otp/request"),
    ("post", "/api/v1/auth/otp/verify"),
    ("post", "/api/v1/auth/login"),
    ("get", "/api/v1/me"),
    # Shops & Collectors & Passport (BE-04, BE-11)
    ("post", "/api/v1/shops"),
    ("get", "/api/v1/shops/me"),
    ("get", "/api/v1/collectors"),
    ("post", "/api/v1/collectors"),
    ("get", "/api/v1/collectors/{collector_id}/passport"),
    ("get", "/api/v1/collectors/{collector_id}/passport/share"),
    # Drop-offs (BE-05, BE-07, BE-08)
    ("post", "/api/v1/dropoffs"),
    ("get", "/api/v1/dropoffs/{dropoff_id}/events"),
    ("get", "/api/v1/dropoffs/{dropoff_id}"),
    ("get", "/api/v1/dropoffs"),
    ("post", "/api/v1/dropoffs/{dropoff_id}/retake"),
    # Admin (BE-04, BE-07, BE-08, BE-15, BE-16)
    ("get", "/api/v1/admin/overview"),
    ("get", "/api/v1/admin/shops"),
    ("post", "/api/v1/admin/shops/{shop_id}/decision"),
    ("get", "/api/v1/admin/reviews"),
    ("post", "/api/v1/admin/reviews/{dropoff_id}"),
    ("post", "/api/v1/admin/companies"),
    ("post", "/api/v1/admin/brand-users"),
    ("get", "/api/v1/admin/bins"),
    ("post", "/api/v1/admin/routes/plan"),
    ("get", "/api/v1/admin/routes"),
    ("post", "/api/v1/admin/pickups/{pickup_id}/collect"),
    ("post", "/api/v1/admin/pickups/{pickup_id}/deliver"),
    # Ledger (BE-06)
    ("get", "/api/v1/ledger"),
    ("get", "/api/v1/ledger/verify"),
    # Brand EPR, Reports, Q&A, Share Links (BE-12, BE-13, BE-14, AG-06)
    ("get", "/api/v1/brand/progress"),
    ("get", "/api/v1/brand/trend"),
    ("get", "/api/v1/brand/shops"),
    ("get", "/api/v1/brand/skus"),
    ("get", "/api/v1/brand/report.pdf"),
    ("get", "/api/v1/brand/report.csv"),
    ("post", "/api/v1/brand/ask"),
    ("get", "/api/v1/brand/share-links"),
    ("post", "/api/v1/brand/share-links"),
    ("delete", "/api/v1/brand/share-links/{link_id}"),
    # Public Audit (BE-14)
    ("get", "/api/v1/audit/{token}"),
    ("get", "/api/v1/audit/{token}/dropoffs/{dropoff_id}"),
    # Meta (FR-OPS-05)
    ("get", "/api/v1/meta/models"),
    ("get", "/api/v1/meta/latency"),
}

_PUBLIC_OPERATIONS: set[tuple[str, str]] = {
    ("get", "/healthz"),
    ("get", "/readyz"),
    ("post", "/api/v1/auth/otp/request"),
    ("post", "/api/v1/auth/otp/verify"),
    ("post", "/api/v1/auth/login"),
    ("post", "/api/v1/shops"),
    ("get", "/api/v1/ledger/verify"),
    ("get", "/api/v1/audit/{token}"),
    ("get", "/api/v1/audit/{token}/dropoffs/{dropoff_id}"),
}

_DECIMAL_SCHEMA_FIELDS: dict[str, tuple[str, ...]] = {
    "DropoffDetailResponse": ("typed_kg", "commission_bdt"),
    "DropoffSummary": ("typed_kg", "payout_bdt", "commission_bdt"),
    "PayoutInfo": ("amount_bdt",),
    "ShopResponse": ("bin_capacity_kg", "bin_current_kg", "bin_fill_pct", "commission_bdt_per_kg"),
    "CategoryProgress": (
        "placed_on_market_kg",
        "collect_target_pct",
        "recycle_target_pct",
        "target_kg",
        "collected_kg",
        "progress_pct",
    ),
    "BrandProgressResponse": ("unattributed_kg",),
    "MonthlyTrendPoint": ("collected_kg",),
    "PartnerShopPoint": ("collected_kg",),
    "SkuBreakdownItem": ("kg",),
    "PickerPassportResponse": ("total_verified_kg", "total_income_bdt"),
    "PassportDailyItem": ("verified_kg", "income_bdt"),
    "BinForecastItem": (
        "bin_capacity_kg",
        "bin_current_kg",
        "fill_pct",
        "ewma_daily_kg",
        "projected_24h_kg",
        "projected_24h_fill_pct",
        "hours_to_threshold",
    ),
    "PickupRouteResponse": ("distance_km",),
    "PickupStopItem": ("planned_kg", "collected_kg"),
    "StreamDestinationItem": ("distance_km", "price_bdt_per_kg"),
}


def _build_in_memory_app() -> Any:
    app_settings = Settings(app_env="test", sms_provider="console")
    shops = FakeShopRepository.with_demo_shop()
    collectors = FakeCollectorRepository.with_demo_collector()
    companies = FakeCompanyRepository.with_demo_company()
    dropoffs = FakeDropoffRepository(shops=shops)
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    telemetry = FakeAgentTelemetryRepository()

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox)

    container = Container.from_settings(
        app_settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        shop_repo=shops,
        collector_repo=collectors,
        company_repo=companies,
        dropoff_query_repo=FakeDropoffQueryRepository(
            dropoffs=dropoffs,
            shops=shops,
            collectors=collectors,
            ledger=ledger,
        ),
        brand_query_repo=FakeBrandQueryRepository.with_demo_catalog(
            companies=companies,
            shops=shops,
            dropoffs=dropoffs,
            ledger=ledger,
            collectors=collectors,
        ),
        passport_query_repo=FakePassportQueryRepository(dropoffs=dropoffs, shops=shops),
        share_link_repo=FakeShareLinkRepository(),
        logistics_query_repo=FakeLogisticsQueryRepository(shops=shops, dropoffs=dropoffs),
        pickup_repo=FakePickupRepository.with_demo_fleet(shops=shops),
        uow_factory=_uow_factory,
        telemetry_repo=telemetry,
        storage=FakeObjectStorage(),
        pipeline=FakeDropoffPipeline(uow_factory=_uow_factory, telemetry_repo=telemetry),
        password_hasher=FakePasswordHasher(),
        sms_sender=FakeSmsSender(),
    )
    return create_app(settings=app_settings, container=container)


def _is_string_or_nullable_string(prop_schema: dict[str, Any]) -> bool:
    if prop_schema.get("type") == "string":
        return True
    any_of = prop_schema.get("anyOf")
    if isinstance(any_of, list):
        types = {branch.get("type") for branch in any_of if isinstance(branch, dict)}
        return "string" in types and "number" not in types
    return False


def test_openapi_v1_exposes_all_p0_and_p1_operations_with_metadata() -> None:
    spec = build_openapi_schema()
    assert spec["info"]["version"] == "1.0.0"

    declared_tags = {t["name"] for t in spec.get("tags", [])}
    actual_operations: set[tuple[str, str]] = set()
    operation_ids: set[str] = set()

    for path, methods in spec["paths"].items():
        for method, operation in methods.items():
            m = method.lower()
            if m not in {"get", "post", "put", "patch", "delete"}:
                continue
            actual_operations.add((m, path))

            op_id = operation.get("operationId")
            assert op_id and op_id not in operation_ids
            operation_ids.add(op_id)

            assert operation.get("summary") or operation.get("description")
            op_tags = operation.get("tags") or []
            assert len(op_tags) >= 1
            assert set(op_tags).issubset(declared_tags), f"Undeclared tag on {m} {path}: {op_tags}"

    missing = EXPECTED_ALL_OPERATIONS - actual_operations
    assert not missing, f"Missing operations in OpenAPI v1: {sorted(missing)}"


def test_openapi_decimal_fields_serialize_as_strings_never_floats() -> None:
    spec = build_openapi_schema()
    schemas = spec["components"]["schemas"]
    assert "ProblemDetail" in schemas

    for schema_name, fields in _DECIMAL_SCHEMA_FIELDS.items():
        props = schemas[schema_name]["properties"]
        for field_name in fields:
            assert _is_string_or_nullable_string(props[field_name]), (
                f"{schema_name}.{field_name} must serialize as string, got {props[field_name]!r}"
            )


async def test_every_protected_api_route_rejects_unauthenticated_with_problem_json() -> None:
    app = _build_in_memory_app()
    spec = app.openapi()
    sample_id = str(uuid4())

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            for path, methods in spec["paths"].items():
                concrete_path = re.sub(r"\{[^}]+\}", sample_id, path)
                for method in methods:
                    m = method.lower()
                    if m not in {"get", "post", "put", "patch", "delete"}:
                        continue
                    if (m, path) in _PUBLIC_OPERATIONS:
                        continue

                    resp = await client.request(m.upper(), concrete_path)
                    assert resp.status_code < 500, f"500 on unauth {m} {path}: {resp.text}"
                    if m in {"get", "delete"}:
                        assert resp.status_code == 401, (
                            f"Expected 401 on unauth {m} {path}, got {resp.status_code}"
                        )
                    else:
                        assert resp.status_code in (401, 422), (
                            f"Expected 401/422 on unauth {m} {path}, got {resp.status_code}"
                        )
                    assert resp.headers["content-type"].startswith("application/problem+json")
                    assert "x-request-id" in resp.headers
                    body = resp.json()
                    assert {"type", "title", "status", "detail", "code"}.issubset(body.keys())


def _assert_rfc9457_or_ok(status_code: int, headers: Any, body_fn: Any) -> None:
    assert status_code < 500
    assert "x-request-id" in headers
    if status_code >= 400:
        assert headers["content-type"].startswith("application/problem+json")
        body = body_fn()
        assert body["status"] == status_code
        assert {"type", "title", "status", "detail", "code"}.issubset(body.keys())


_SAFE_PATH_CHARS = st.text(
    alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd"), whitelist_characters="-_"),
    min_size=1,
    max_size=32,
)


def test_hypothesis_contract_fuzzing_never_returns_500_and_enforces_problem_json() -> None:
    app = _build_in_memory_app()
    with TestClient(app) as client:

        @settings(max_examples=25, deadline=None)
        @given(
            token=_SAFE_PATH_CHARS,
            bad_uuid=_SAFE_PATH_CHARS,
            from_seq=st.integers(min_value=-10, max_value=20),
            to_seq=st.integers(min_value=-10, max_value=20),
            email=st.text(min_size=0, max_size=40),
        )
        def _run_fuzz(
            token: str,
            bad_uuid: str,
            from_seq: int,
            to_seq: int,
            email: str,
        ) -> None:
            r1 = client.get(f"/api/v1/audit/{token}")
            _assert_rfc9457_or_ok(r1.status_code, r1.headers, r1.json)

            r2 = client.get(f"/api/v1/ledger/verify?from_seq={from_seq}&to_seq={to_seq}")
            _assert_rfc9457_or_ok(r2.status_code, r2.headers, r2.json)

            r3 = client.post("/api/v1/auth/login", json={"email": email, "password": "x"})
            _assert_rfc9457_or_ok(r3.status_code, r3.headers, r3.json)

            r4 = client.get(f"/api/v1/collectors/{bad_uuid}/passport")
            _assert_rfc9457_or_ok(r4.status_code, r4.headers, r4.json)

        _run_fuzz()


def test_export_openapi_cli_writes_valid_json(tmp_path: Path) -> None:
    out_file = tmp_path / "openapi.json"
    exit_code = export_main([str(out_file)])
    assert exit_code == 0
    parsed = json.loads(out_file.read_text(encoding="utf-8"))
    assert parsed["info"]["title"] == "Phero API"
    assert parsed["info"]["version"] == "1.0.0"
    assert "/api/v1/admin/routes/plan" in parsed["paths"]
