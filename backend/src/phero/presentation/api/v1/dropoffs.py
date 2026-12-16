"""Drop-off submit & live SSE wired (BE-05); read/list/retake stubs wired in BE-07/08."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import StreamingResponse

from phero.application.ports.auth import Principal
from phero.application.use_cases.dropoffs import MAX_IMAGE_BYTES, SubmitDropoffInput
from phero.container import Container
from phero.domain.values import DropoffStatus as DomainDropoffStatus
from phero.domain.values import RewardType as DomainRewardType
from phero.domain.values import UserRole
from phero.presentation.api.v1._stubs import (
    sample_dropoff_detail,
    sample_dropoff_summary,
)
from phero.presentation.deps import get_container, optional_bearer_token, require_roles
from phero.presentation.schemas.common import PROBLEM_RESPONSES, DropoffStatus, RewardType
from phero.presentation.schemas.dropoffs import (
    DropoffAcceptedResponse,
    DropoffDetailResponse,
    DropoffListResponse,
)

router = APIRouter(prefix="/dropoffs", tags=["dropoffs"])

_SSE_TERMINAL_OR_PAUSED: frozenset[DomainDropoffStatus] = frozenset(
    {
        DomainDropoffStatus.RETAKE_REQUESTED,
        DomainDropoffStatus.HELD,
        DomainDropoffStatus.BLOCKED,
        DomainDropoffStatus.APPROVED,
        DomainDropoffStatus.PAID,
        DomainDropoffStatus.PAYOUT_FAILED,
        DomainDropoffStatus.REJECTED,
    }
)


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=DropoffAcceptedResponse,
    responses=PROBLEM_RESPONSES,
)
async def submit_dropoff(
    principal: Annotated[Principal, Depends(require_roles(UserRole.SHOPKEEPER))],
    container: Annotated[Container, Depends(get_container)],
    background_tasks: BackgroundTasks,
    mat_photo: Annotated[UploadFile, File(description="Mat sample photo (JPEG/PNG/WebP, <= 8 MB)")],
    scale_photo: Annotated[UploadFile, File(description="Scale display photo (<= 8 MB)")],
    collector_phone: Annotated[str, Form(min_length=10, max_length=20)],
    typed_kg: Annotated[Decimal, Form(ge=Decimal("0.05"), le=Decimal("50"))],
    reward: Annotated[RewardType, Form()],
    idempotency_key: Annotated[UUID, Form()],
    all_items_on_mat: Annotated[bool, Form()] = False,
    gps_lat: Annotated[float | None, Form()] = None,
    gps_lng: Annotated[float | None, Form()] = None,
    gps_accuracy_m: Annotated[float | None, Form()] = None,
    captured_at: Annotated[datetime | None, Form()] = None,
    exif_taken_at: Annotated[datetime | None, Form()] = None,
) -> DropoffAcceptedResponse:
    """Validate, sanitize, store photos, persist drop-off idempotently, start pipeline (BE-05)."""
    _ = gps_accuracy_m
    # Read at most MAX_IMAGE_BYTES + 1 bytes to bound memory before 413 check.
    mat_bytes = await mat_photo.read(MAX_IMAGE_BYTES + 1)
    scale_bytes = await scale_photo.read(MAX_IMAGE_BYTES + 1)

    result = await container.submit_dropoff_use_case().execute(
        principal=principal,
        data=SubmitDropoffInput(
            mat_photo_bytes=mat_bytes,
            scale_photo_bytes=scale_bytes,
            collector_phone=collector_phone,
            typed_kg=typed_kg,
            reward=DomainRewardType(reward.value),
            idempotency_key=str(idempotency_key),
            all_items_on_mat=all_items_on_mat,
            gps_lat=gps_lat,
            gps_lng=gps_lng,
            captured_at=captured_at,
            exif_taken_at=exif_taken_at,
        ),
    )

    if result.should_start_pipeline:
        background_tasks.add_task(container.pipeline.start, result.dropoff.id)

    response_status = (
        DropoffStatus.PROCESSING
        if result.dropoff.status == DomainDropoffStatus.RECEIVED
        else DropoffStatus(result.dropoff.status.value)
    )
    return DropoffAcceptedResponse(
        id=result.dropoff.id,
        code=result.dropoff.code,
        status=response_status,
        events_url=f"/api/v1/dropoffs/{result.dropoff.id}/events",
    )


@router.get(
    "/{dropoff_id}/events",
    responses={
        200: {
            "description": "Server-Sent Events stream of agent progress and decision",
            "content": {"text/event-stream": {}},
        },
        **PROBLEM_RESPONSES,
    },
)
async def stream_dropoff_events(
    dropoff_id: UUID,
    principal: Annotated[Principal, Depends(require_roles(UserRole.SHOPKEEPER, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
) -> StreamingResponse:
    """Stream live drop-off agent_steps over Server-Sent Events (FR-DROP-06, buildplan §7.3)."""
    await container.authorize_dropoff_use_case().execute(
        principal=principal,
        dropoff_id=dropoff_id,
    )

    async def _event_stream() -> AsyncIterator[str]:
        last_step_id = 0
        for _ in range(container.sse_max_polls):
            steps = await container.telemetry_repo.list_steps_for_dropoff(
                dropoff_id,
                after_id=last_step_id,
            )
            for step in steps:
                last_step_id = step.id
                step_payload = {
                    "node": step.node,
                    "ok": step.ok,
                    "ms": step.duration_ms,
                    "summary": step.summary,
                }
                yield f"event: step\ndata: {json.dumps(step_payload)}\n\n"

            async with container.uow_factory() as uow:
                current = await uow.dropoffs.get(dropoff_id)

            if current is not None and current.status in _SSE_TERMINAL_OR_PAUSED:
                decision_payload = {
                    "status": current.status.value,
                    "reasons": list(current.reasons),
                }
                yield f"event: decision\ndata: {json.dumps(decision_payload)}\n\n"

                if current.status == DomainDropoffStatus.PAID and current.payout_bdt is not None:
                    payout_payload = {
                        "status": "sent",
                        "amount_bdt": str(current.payout_bdt),
                    }
                    yield f"event: payout\ndata: {json.dumps(payout_payload)}\n\n"

                done_payload = {"final_status": current.status.value}
                yield f"event: done\ndata: {json.dumps(done_payload)}\n\n"
                return

            await asyncio.sleep(container.sse_poll_interval_s)

        yield f"event: done\ndata: {json.dumps({'final_status': 'processing'})}\n\n"

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get(
    "/{dropoff_id}",
    response_model=DropoffDetailResponse,
    responses=PROBLEM_RESPONSES,
)
async def get_dropoff(
    dropoff_id: UUID,
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> DropoffDetailResponse:
    """Return full drop-off evidence, detections, brand shares, checks, payout (wired in BE-07)."""
    return sample_dropoff_detail(dropoff_id)


@router.get("", response_model=DropoffListResponse, responses=PROBLEM_RESPONSES)
async def list_dropoffs(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    status_filter: Annotated[DropoffStatus | None, Query(alias="status")] = None,
    from_dt: Annotated[datetime | None, Query(alias="from")] = None,
    to_dt: Annotated[datetime | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> DropoffListResponse:
    """List drop-offs scoped to the caller's shop or all shops (wired in BE-07)."""
    _ = (status_filter, from_dt, to_dt, limit, cursor)
    return DropoffListResponse(items=[sample_dropoff_summary()], next_cursor=None)


@router.post(
    "/{dropoff_id}/retake",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=DropoffAcceptedResponse,
    responses=PROBLEM_RESPONSES,
)
async def submit_retake(
    dropoff_id: UUID,
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    mat_photo: Annotated[UploadFile, File(description="Replacement mat photo (<= 8 MB)")],
    exif_taken_at: Annotated[datetime | None, Form()] = None,
) -> DropoffAcceptedResponse:
    """Upload a replacement mat photo and resume the paused pipeline (wired in BE-08)."""
    _ = (mat_photo, exif_taken_at)
    return DropoffAcceptedResponse(
        id=dropoff_id,
        code="D-1043",
        status=DropoffStatus.PROCESSING,
        events_url=f"/api/v1/dropoffs/{dropoff_id}/events",
    )
