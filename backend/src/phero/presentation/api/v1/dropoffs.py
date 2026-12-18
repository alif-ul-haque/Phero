"""Drop-off submit, SSE, read, and list endpoints wired (BE-05/07); retake stubbed (BE-08)."""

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
from phero.application.ports.dropoff_queries import DropoffSummaryView
from phero.application.use_cases.dropoff_reads import DropoffDetailWithUrls
from phero.application.use_cases.dropoffs import MAX_IMAGE_BYTES, SubmitDropoffInput
from phero.container import Container
from phero.domain.values import DropoffStatus as DomainDropoffStatus
from phero.domain.values import RewardType as DomainRewardType
from phero.domain.values import UserRole
from phero.presentation.deps import get_container, require_roles
from phero.presentation.schemas.common import (
    PROBLEM_RESPONSES,
    BrandSource,
    CheckResult,
    DetectorClass,
    DropoffStatus,
    EprCategory,
    ImageKind,
    LedgerEventType,
    PayoutProvider,
    PayoutStatus,
    ReasonCode,
    RewardType,
)
from phero.presentation.schemas.dropoffs import (
    BrandShareItem,
    DecisionInfo,
    DetectionItem,
    DropoffAcceptedResponse,
    DropoffCollectorRef,
    DropoffDetailResponse,
    DropoffImageItem,
    DropoffListResponse,
    DropoffShopRef,
    DropoffSummary,
    IntegrityCheckItem,
    LedgerRefItem,
    PayoutInfo,
)

router = APIRouter(prefix="/dropoffs", tags=["dropoffs"])

_SSE_TERMINAL_OR_PAUSED: frozenset[DomainDropoffStatus] = frozenset(
    {
        DomainDropoffStatus.RETAKE_REQUESTED,
        DomainDropoffStatus.HELD,
        DomainDropoffStatus.BLOCKED,
        DomainDropoffStatus.PAID,
        DomainDropoffStatus.PAYOUT_FAILED,
        DomainDropoffStatus.REJECTED,
    }
)


def map_dropoff_detail_response(result: DropoffDetailWithUrls) -> DropoffDetailResponse:
    """Convert a DropoffDetailWithUrls view into the exact §7.3 DropoffDetailResponse schema."""
    d = result.detail
    return DropoffDetailResponse(
        id=d.id,
        code=d.code,
        status=DropoffStatus(d.status.value),
        typed_kg=d.typed_kg,
        reward=RewardType(d.reward.value),
        all_items_on_mat=d.all_items_on_mat,
        retakes=d.retakes,
        gps_lat=d.gps_lat,
        gps_lng=d.gps_lng,
        gps_distance_m=d.gps_distance_m,
        shop=DropoffShopRef(id=d.shop_id, code=d.shop_code, name=d.shop_name),
        collector=DropoffCollectorRef(
            id=d.collector_id,
            code=d.collector_code,
            name=d.collector_name,
            msisdn_masked=d.collector_msisdn_masked,
        ),
        images=[
            DropoffImageItem(
                kind=ImageKind(img.kind),
                attempt=img.attempt,
                url=img.url,
                sha256=img.sha256,
            )
            for img in result.images
        ],
        detections=[
            DetectionItem(
                cls=DetectorClass(det.cls),
                conf=det.conf,
                box=det.box,
                brand=det.brand,
                brand_conf=det.brand_conf,
                brand_source=BrandSource(det.brand_source),
            )
            for det in d.detections
        ],
        shares=[
            BrandShareItem(
                brand=share.brand,
                epr_category=EprCategory(share.epr_category.value),
                items=share.items,
                share_pct=share.share_pct,
                kg=share.kg,
            )
            for share in d.shares
        ],
        checks=[
            IntegrityCheckItem(
                code=ReasonCode(chk.code),
                result=CheckResult(chk.result),
                value=chk.value,
                threshold=chk.threshold,
            )
            for chk in d.checks
        ],
        decision=DecisionInfo(
            status=DropoffStatus(d.status.value),
            reasons=[ReasonCode(r) for r in d.reasons],
            decided_at=d.decided_at,
        ),
        payout=(
            PayoutInfo(
                provider=PayoutProvider(d.payout.provider.value),
                amount_bdt=d.payout.amount_bdt,
                ref=d.payout.ref,
                status=PayoutStatus(d.payout.status.value),
                simulated=d.payout.simulated,
            )
            if d.payout is not None
            else None
        ),
        commission_bdt=d.commission_bdt,
        ledger=[
            LedgerRefItem(
                seq=entry.seq,
                event=LedgerEventType(entry.event.value),
                prev_hash=entry.prev_hash,
                hash=entry.hash,
            )
            for entry in d.ledger
        ],
        model_versions=d.model_versions,
        received_at=d.received_at,
    )


def map_dropoff_summary(summary: DropoffSummaryView) -> DropoffSummary:
    """Convert a DropoffSummaryView into the DropoffSummary schema."""
    return DropoffSummary(
        id=summary.id,
        code=summary.code,
        status=DropoffStatus(summary.status.value),
        typed_kg=summary.typed_kg,
        reward=RewardType(summary.reward.value),
        payout_bdt=summary.payout_bdt,
        commission_bdt=summary.commission_bdt,
        reasons=[ReasonCode(r) for r in summary.reasons],
        shop=DropoffShopRef(
            id=summary.shop_id,
            code=summary.shop_code,
            name=summary.shop_name,
        ),
        collector=DropoffCollectorRef(
            id=summary.collector_id,
            code=summary.collector_code,
            name=summary.collector_name,
            msisdn_masked=summary.collector_msisdn_masked,
        ),
        received_at=summary.received_at,
        decided_at=summary.decided_at,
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
    container.upload_limiter.use(principal.shop_id)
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
        settled = False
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
                if steps or not settled:
                    # The status is saved before the last steps are: read until nothing is new.
                    settled = True
                    await asyncio.sleep(container.sse_poll_interval_s)
                    continue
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
    principal: Annotated[Principal, Depends(require_roles(UserRole.SHOPKEEPER, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
) -> DropoffDetailResponse:
    """Return full drop-off evidence with <=15-min presigned photo URLs (BE-07, buildplan §7.3)."""
    result = await container.get_dropoff_detail_use_case().execute(
        principal=principal,
        dropoff_id=dropoff_id,
    )
    return map_dropoff_detail_response(result)


@router.get("", response_model=DropoffListResponse, responses=PROBLEM_RESPONSES)
async def list_dropoffs(
    principal: Annotated[Principal, Depends(require_roles(UserRole.SHOPKEEPER, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    status_filter: Annotated[DropoffStatus | None, Query(alias="status")] = None,
    from_dt: Annotated[datetime | None, Query(alias="from")] = None,
    to_dt: Annotated[datetime | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> DropoffListResponse:
    """List drop-offs scoped to caller's shop (shopkeeper) or all shops (admin) (BE-07)."""
    domain_status = DomainDropoffStatus(status_filter.value) if status_filter is not None else None
    page = await container.list_dropoffs_use_case().execute(
        principal=principal,
        status=domain_status,
        from_dt=from_dt,
        to_dt=to_dt,
        limit=limit,
        cursor=cursor,
    )
    return DropoffListResponse(
        items=[map_dropoff_summary(item) for item in page.items],
        next_cursor=page.next_cursor,
    )


@router.post(
    "/{dropoff_id}/retake",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=DropoffAcceptedResponse,
    responses=PROBLEM_RESPONSES,
)
async def submit_retake(
    dropoff_id: UUID,
    principal: Annotated[Principal, Depends(require_roles(UserRole.SHOPKEEPER))],
    container: Annotated[Container, Depends(get_container)],
    background_tasks: BackgroundTasks,
    mat_photo: Annotated[UploadFile, File(description="Replacement mat photo (<= 8 MB)")],
    exif_taken_at: Annotated[datetime | None, Form()] = None,
) -> DropoffAcceptedResponse:
    """Upload a replacement mat photo and resume the paused pipeline (BE-08, FR-DROP-07)."""
    container.upload_limiter.use(principal.shop_id)
    mat_bytes = await mat_photo.read(MAX_IMAGE_BYTES + 1)
    outcome = await container.submit_retake_use_case().execute(
        principal=principal,
        dropoff_id=dropoff_id,
        mat_photo_bytes=mat_bytes,
        exif_taken_at=exif_taken_at,
    )
    background_tasks.add_task(container.pipeline.resume, dropoff_id, outcome.resume_payload)
    return DropoffAcceptedResponse(
        id=outcome.dropoff.id,
        code=outcome.dropoff.code,
        status=DropoffStatus(outcome.dropoff.status.value),
        events_url=f"/api/v1/dropoffs/{outcome.dropoff.id}/events",
    )
