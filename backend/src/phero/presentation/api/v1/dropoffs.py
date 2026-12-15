"""Drop-off submit, SSE progress, read, list, and retake endpoints (OpenAPI v0 stubs)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import StreamingResponse

from phero.presentation.api.v1._stubs import (
    STUB_DROPOFF_ID,
    sample_dropoff_detail,
    sample_dropoff_summary,
)
from phero.presentation.deps import optional_bearer_token
from phero.presentation.schemas.common import PROBLEM_RESPONSES, DropoffStatus, RewardType
from phero.presentation.schemas.dropoffs import (
    DropoffAcceptedResponse,
    DropoffDetailResponse,
    DropoffListResponse,
)

router = APIRouter(prefix="/dropoffs", tags=["dropoffs"])


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=DropoffAcceptedResponse,
    responses=PROBLEM_RESPONSES,
)
async def submit_dropoff(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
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
    """Accept a shop drop-off upload and start asynchronous agent verification."""
    _ = (
        mat_photo,
        scale_photo,
        collector_phone,
        typed_kg,
        reward,
        idempotency_key,
        all_items_on_mat,
        gps_lat,
        gps_lng,
        gps_accuracy_m,
        captured_at,
        exif_taken_at,
    )
    return DropoffAcceptedResponse(
        id=STUB_DROPOFF_ID,
        code="D-1043",
        status=DropoffStatus.PROCESSING,
        events_url=f"/api/v1/dropoffs/{STUB_DROPOFF_ID}/events",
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
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> StreamingResponse:
    """Stream live drop-off agent steps over Server-Sent Events (buildplan §7.3)."""
    _ = dropoff_id

    async def _event_stream() -> AsyncIterator[str]:
        events = [
            (
                "step",
                {
                    "node": "detect",
                    "ok": True,
                    "ms": 412,
                    "summary": {
                        "items": 24,
                        "by_class": {"sachet_packet": 17, "polythene_film": 4},
                    },
                },
            ),
            ("decision", {"status": "paid", "reasons": []}),
            (
                "payout",
                {
                    "status": "sent",
                    "provider": "simulated",
                    "amount_bdt": "34.00",
                    "ref": "SIM-8F3A21",
                },
            ),
            ("done", {"final_status": "paid"}),
        ]
        for event_name, payload in events:
            yield f"event: {event_name}\ndata: {json.dumps(payload)}\n\n"

    return StreamingResponse(_event_stream(), media_type="text/event-stream")


@router.get(
    "/{dropoff_id}",
    response_model=DropoffDetailResponse,
    responses=PROBLEM_RESPONSES,
)
async def get_dropoff(
    dropoff_id: UUID,
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> DropoffDetailResponse:
    """Return full drop-off evidence, detections, brand shares, checks, payout, and ledger refs."""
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
    """List drop-offs scoped to the caller's shop (shopkeeper) or all shops (admin)."""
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
    """Upload a replacement mat photo and resume the paused drop-off pipeline (max 2 retakes)."""
    _ = (mat_photo, exif_taken_at)
    return DropoffAcceptedResponse(
        id=dropoff_id,
        code="D-1043",
        status=DropoffStatus.PROCESSING,
        events_url=f"/api/v1/dropoffs/{dropoff_id}/events",
    )
