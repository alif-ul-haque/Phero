"""Unprefixed liveness (/healthz) and readiness (/readyz) endpoints (FR-OPS-01)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from phero.container import Container
from phero.presentation.deps import get_container
from phero.presentation.errors import problem_response

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    """Liveness probe: returns 200 whenever the API process is running."""
    return {"status": "ok"}


@router.get("/readyz", response_model=None)
async def readyz(
    container: Annotated[Container, Depends(get_container)],
) -> dict[str, Any] | JSONResponse:
    """Readiness probe: verifies database, storage, and model probes registered on the container."""
    all_ok, checks = await container.check_readiness()
    serialized = {
        name: {"ok": status.ok, **({"detail": status.detail} if status.detail else {})}
        for name, status in checks.items()
    }
    if not all_ok:
        return problem_response(
            status_code=503,
            code="SERVICE_NOT_READY",
            title="Service not ready",
            detail="One or more required subsystems are not ready.",
            extra={"checks": serialized},
        )
    return {"status": "ready", "checks": serialized}
