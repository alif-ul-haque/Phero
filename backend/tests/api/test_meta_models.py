"""Tests for /api/v1/meta/models and ModelsReadinessCheck (FR-OPS-01/05)."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from phero.application.ports.auth import Principal
from phero.config import Settings
from phero.container import Container
from phero.domain.values import UserRole
from phero.infrastructure.ai.models.manifest import ModelsReadinessCheck
from phero.presentation.main import create_app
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
