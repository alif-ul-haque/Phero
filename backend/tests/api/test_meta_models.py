"""Tests for /api/v1/meta/models and ModelsReadinessCheck (FR-OPS-01/05)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from httpx import ASGITransport, AsyncClient, Response

from phero.application.ports.auth import Principal
from phero.config import Settings
from phero.container import Container
from phero.domain.values import UserRole
from phero.infrastructure.ai.models.manifest import ModelsReadinessCheck
from phero.presentation.main import create_app
from tests.fakes.pipeline import FakeAgentTelemetryRepository
from tests.fakes.uow import FakeUnitOfWork


async def test_models_readiness_check_gates_on_manifest_files(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "models": {
                    "detector": {
                        "version": "s1",
                        "task": "detect",
                        "licence": "AGPL-3.0",
                        "files": [{"path": "model.onnx", "size": 3, "sha256": "abc"}],
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    models_dir = tmp_path / "models"
    settings = Settings(app_env="test", models_dir=str(models_dir), model_manifest=str(manifest))
    probe = ModelsReadinessCheck(settings)

    missing_status = await probe.check()
    assert missing_status.ok is False
    assert "detector/model.onnx" in (missing_status.detail or "")

    model_file = models_dir / "detector" / "model.onnx"
    model_file.parent.mkdir(parents=True, exist_ok=True)
    model_file.write_bytes(b"123")

    ready_status = await probe.check()
    assert ready_status.ok is True


async def test_meta_models_requires_admin_and_lists_manifest(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "models": {
                    "detector": {
                        "version": "s1",
                        "task": "find plastic items",
                        "licence": "AGPL-3.0",
                        "files": [{"path": "model.onnx", "size": 3, "sha256": "deadbeef"}],
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    models_dir = tmp_path / "models"
    (models_dir / "detector").mkdir(parents=True, exist_ok=True)
    (models_dir / "detector" / "model.onnx").write_bytes(b"123")

    settings = Settings(
        app_env="test",
        models_dir=str(models_dir),
        model_manifest=str(manifest),
        ort_num_threads=2,
    )
    container = Container.from_settings(settings, uow_factory=lambda: FakeUnitOfWork())
    app = create_app(settings=settings, container=container)

    brand_token = container.token_service.issue(
        Principal(user_id=uuid4(), role=UserRole.BRAND, company_id=uuid4()),
        ttl_min=60,
    )
    admin_token = container.token_service.issue(
        Principal(user_id=uuid4(), role=UserRole.ADMIN),
        ttl_min=60,
    )

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            unauth = await client.get("/api/v1/meta/models")
            assert unauth.status_code == 401

            forbidden = await client.get(
                "/api/v1/meta/models",
                headers={"Authorization": f"Bearer {brand_token}"},
            )
            assert forbidden.status_code == 403

            resp = await client.get(
                "/api/v1/meta/models",
                headers={"Authorization": f"Bearer {admin_token}"},
            )

    assert resp.status_code == 200
    body = resp.json()
    assert body["ort_num_threads"] == 2
    assert body["models"] == [
        {
            "name": "detector",
            "version": "s1",
            "task": "find plastic items",
            "licence": "AGPL-3.0",
            "ready": True,
            "files": [
                {
                    "path": "model.onnx",
                    "size": 3,
                    "sha256": "deadbeef",
                    "present": True,
                }
            ],
        }
    ]


async def test_admin_sees_how_long_each_agent_step_takes() -> None:
    telemetry = FakeAgentTelemetryRepository()
    run_id = await telemetry.start_run(graph="dropoff", thread_id="t", entity_id=uuid4())
    now = datetime.now(UTC)
    for node, took, at in [
        ("detect", 100, now),
        ("detect", 300, now),
        ("detect", 200, now),
        ("payout", 5, now),
        ("payout", 900, now - timedelta(days=8)),  # older than a week
    ]:
        await telemetry.add_step(
            run_id, node=node, started_at=at, duration_ms=took, ok=True, summary={}
        )
    settings = Settings(app_env="test")
    container = Container.from_settings(
        settings, uow_factory=lambda: FakeUnitOfWork(), telemetry_repo=telemetry
    )
    app = create_app(settings=settings, container=container)

    async def get(role: UserRole, query: str = "") -> Response:
        token = container.token_service.issue(Principal(user_id=uuid4(), role=role), ttl_min=60)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get(
                f"/api/v1/meta/latency{query}", headers={"Authorization": f"Bearer {token}"}
            )

    async with app.router.lifespan_context(app):
        assert (await get(UserRole.SHOPKEEPER)).status_code == 403
        assert (await get(UserRole.ADMIN, "?days=0")).status_code == 422
        answer = await get(UserRole.ADMIN)
    assert answer.json()["nodes"] == [
        {"node": "detect", "runs": 3, "median_ms": 200, "p95_ms": 300},
        {"node": "payout", "runs": 1, "median_ms": 5, "p95_ms": 5},
    ]
