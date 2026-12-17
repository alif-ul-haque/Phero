"""Model manifest reader and /readyz readiness probe for ONNX model artifacts (FR-OPS-01/05)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from phero.application.ports.readiness import CheckStatus
from phero.config import Settings


@dataclass(frozen=True, slots=True)
class ModelFileStatus:
    """Status of a single file listed in ml/models/manifest.json."""

    path: str
    size: int
    sha256: str
    present: bool


@dataclass(frozen=True, slots=True)
class ModelArtifactStatus:
    """Status of a logical model entry in ml/models/manifest.json."""

    name: str
    version: str
    task: str
    licence: str
    ready: bool
    files: tuple[ModelFileStatus, ...]


def resolve_manifest_path(manifest_setting: str) -> Path | None:
    """Resolve manifest path relative to CWD, repo root, or /app."""
    candidate = Path(manifest_setting)
    if candidate.is_file():
        return candidate
    for base in (Path("/app"), Path(__file__).resolve().parents[5]):
        joined = base / manifest_setting
        if joined.is_file():
            return joined
    return None


def inspect_manifest_models(settings: Settings) -> list[ModelArtifactStatus]:
    """Read manifest.json and report presence of each declared model file under models_dir."""
    manifest_path = resolve_manifest_path(settings.model_manifest)
    if manifest_path is None:
        return []

    raw: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
    models_map = raw.get("models", {})
    if not isinstance(models_map, dict):
        return []

    models_dir = Path(settings.models_dir)
    statuses: list[ModelArtifactStatus] = []
    for name, entry in models_map.items():
        if not isinstance(entry, dict):
            continue
        file_statuses: list[ModelFileStatus] = []
        for file_item in entry.get("files", []):
            rel = str(file_item.get("path", ""))
            expected_path = models_dir / str(name) / rel
            file_statuses.append(
                ModelFileStatus(
                    path=rel,
                    size=int(file_item.get("size", 0)),
                    sha256=str(file_item.get("sha256", "")),
                    present=expected_path.is_file(),
                )
            )
        statuses.append(
            ModelArtifactStatus(
                name=str(name),
                version=str(entry.get("version", "")),
                task=str(entry.get("task", "")),
                licence=str(entry.get("licence", "")),
                ready=bool(file_statuses) and all(f.present for f in file_statuses),
                files=tuple(file_statuses),
            )
        )
    return statuses


class ModelsReadinessCheck:
    """Readiness probe verifying all manifest model files exist under models_dir."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def check(self) -> CheckStatus:
        manifest_path = resolve_manifest_path(self._settings.model_manifest)
        if manifest_path is None:
            return CheckStatus(
                ok=False,
                detail=f"Model manifest not found: {self._settings.model_manifest}",
            )

        statuses = inspect_manifest_models(self._settings)
        if not statuses:
            return CheckStatus(ok=False, detail="Model manifest contains no models")

        missing = [
            f"{model.name}/{file.path}"
            for model in statuses
            for file in model.files
            if not file.present
        ]
        if missing:
            return CheckStatus(ok=False, detail=f"Missing model files: {', '.join(missing)}")
        return CheckStatus(ok=True)
