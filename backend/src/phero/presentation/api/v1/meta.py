"""What runs on this server: the models (FR-OPS-05) and how long the agent takes (OPS-06)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from phero.application.ports.auth import Principal
from phero.config import Settings
from phero.container import Container
from phero.domain.values import UserRole
from phero.infrastructure.ai.models.manifest import inspect_manifest_models
from phero.presentation.deps import get_container, require_roles
from phero.presentation.schemas.common import PROBLEM_RESPONSES

router = APIRouter(prefix="/meta", tags=["meta"])


class ModelFileResponse(BaseModel):
    path: str
    size: int
    sha256: str
    present: bool


class ModelInfoResponse(BaseModel):
    name: str
    version: str
    task: str
    licence: str
    ready: bool
    files: list[ModelFileResponse]


class ModelsMetaResponse(BaseModel):
    models_dir: str
    ort_num_threads: int
    models: list[ModelInfoResponse]


class NodeLatencyResponse(BaseModel):
    node: str
    runs: int
    median_ms: int
    p95_ms: int


class LatencyResponse(BaseModel):
    graph: str
    days: int
    nodes: list[NodeLatencyResponse]


@router.get(
    "/latency",
    response_model=LatencyResponse,
    responses={401: PROBLEM_RESPONSES[401], 403: PROBLEM_RESPONSES[403]},
)
async def agent_latency(
    _admin: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    days: Annotated[int, Query(ge=1, le=365)] = 7,
) -> LatencyResponse:
    """Median and p95 of every step of the drop-off agent, the slowest first."""
    graph = "dropoff"
    since = datetime.now(UTC) - timedelta(days=days)
    rows = await container.telemetry_repo.latency_by_node(graph=graph, since=since)
    return LatencyResponse(
        graph=graph,
        days=days,
        nodes=[
            NodeLatencyResponse(
                node=row.node, runs=row.runs, median_ms=row.median_ms, p95_ms=row.p95_ms
            )
            for row in rows
        ],
    )


@router.get(
    "/models",
    response_model=ModelsMetaResponse,
    responses={401: PROBLEM_RESPONSES[401], 403: PROBLEM_RESPONSES[403]},
)
async def list_active_models(
    _admin: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
) -> ModelsMetaResponse:
    """List declared ONNX models, versions, sha256 checksums, and local presence."""
    settings: Settings = container.settings
    statuses = inspect_manifest_models(settings)
    return ModelsMetaResponse(
        models_dir=settings.models_dir,
        ort_num_threads=settings.ort_num_threads,
        models=[
            ModelInfoResponse(
                name=model.name,
                version=model.version,
                task=model.task,
                licence=model.licence,
                ready=model.ready,
                files=[
                    ModelFileResponse(
                        path=f.path,
                        size=f.size,
                        sha256=f.sha256,
                        present=f.present,
                    )
                    for f in model.files
                ],
            )
            for model in statuses
        ],
    )
