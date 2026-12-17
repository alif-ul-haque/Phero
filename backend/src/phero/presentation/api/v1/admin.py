"""Admin endpoints: overview, shop approvals, review queue/decisions, and accounts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from phero.application.ports.auth import Principal
from phero.container import Container
from phero.domain.values import CompanyKind as DomainCompanyKind
from phero.domain.values import ShopStatus as DomainShopStatus
from phero.domain.values import UserRole
from phero.presentation.api.v1.dropoffs import map_dropoff_detail_response
from phero.presentation.api.v1.shops import map_shop_response
from phero.presentation.deps import get_container, require_roles
from phero.presentation.schemas.common import (
    PROBLEM_RESPONSES,
    CompanyKind,
    DropoffStatus,
    LedgerEventType,
    ReviewDecision,
    ShopStatus,
)
from phero.presentation.schemas.dropoffs import (
    AdminOverviewResponse,
    LedgerRefItem,
    ReviewDecisionRequest,
    ReviewDecisionResponse,
    ReviewQueueResponse,
)
from phero.presentation.schemas.shops import (
    BinForecastItem,
    BinForecastListResponse,
    BrandUserCreateRequest,
    BrandUserResponse,
    CompanyCreateRequest,
    CompanyResponse,
    ShopDecisionRequest,
    ShopDecisionResponse,
    ShopListResponse,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview", response_model=AdminOverviewResponse, responses=PROBLEM_RESPONSES)
async def admin_overview(
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
) -> AdminOverviewResponse:
    """Return live counts requiring admin attention and the latest ledger head (BE-07)."""
    view = await container.get_admin_overview_use_case().execute()
    return AdminOverviewResponse(
        pending_shops=view.pending_shops,
        held_reviews=view.held_reviews,
        payout_failures=view.payout_failures,
        verified_kg_today=view.verified_kg_today,
        latest_ledger=(
            LedgerRefItem(
                seq=view.latest_ledger.seq,
                event=LedgerEventType(view.latest_ledger.event.value),
                prev_hash=view.latest_ledger.prev_hash,
                hash=view.latest_ledger.hash,
            )
            if view.latest_ledger is not None
            else None
        ),
    )


@router.get("/shops", response_model=ShopListResponse, responses=PROBLEM_RESPONSES)
async def list_admin_shops(
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    status_filter: Annotated[ShopStatus | None, Query(alias="status")] = ShopStatus.PENDING,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> ShopListResponse:
    """List shops filtered by approval status for the admin queue (FR-SHOP-02)."""
    _ = cursor
    domain_status = DomainShopStatus(status_filter.value) if status_filter is not None else None
    shops = await container.list_admin_shops_use_case().execute(
        status=domain_status,
        limit=limit,
    )
    return ShopListResponse(
        items=[map_shop_response(shop) for shop in shops],
        next_cursor=None,
    )


@router.post(
    "/shops/{shop_id}/decision",
    response_model=ShopDecisionResponse,
    responses=PROBLEM_RESPONSES,
)
async def decide_shop(
    shop_id: UUID,
    body: ShopDecisionRequest,
    principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
) -> ShopDecisionResponse:
    """Approve or reject a pending partner shop application (FR-SHOP-02)."""
    updated, decided_at = await container.decide_shop_use_case().execute(
        shop_id=shop_id,
        approve=(body.decision == ReviewDecision.APPROVE),
        reviewer_id=principal.user_id,
    )
    return ShopDecisionResponse(
        id=updated.id,
        code=updated.code,
        status=ShopStatus(updated.status.value),
        decided_at=decided_at,
    )


@router.get("/reviews", response_model=ReviewQueueResponse, responses=PROBLEM_RESPONSES)
async def list_reviews(
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> ReviewQueueResponse:
    """List held drop-offs with full evidence and presigned photo URLs (BE-08, FR-DEC-03)."""
    page = await container.list_held_reviews_use_case().execute(limit=limit, cursor=cursor)
    return ReviewQueueResponse(
        items=[map_dropoff_detail_response(item) for item in page.items],
        next_cursor=page.next_cursor,
    )


@router.post(
    "/reviews/{dropoff_id}",
    response_model=ReviewDecisionResponse,
    responses=PROBLEM_RESPONSES,
)
async def decide_review(
    dropoff_id: UUID,
    body: ReviewDecisionRequest,
    principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    background_tasks: BackgroundTasks,
) -> ReviewDecisionResponse:
    """Approve or reject a held drop-off and resume the paused agent graph (BE-08)."""
    outcome = await container.review_dropoff_use_case().execute(
        dropoff_id=dropoff_id,
        reviewer_id=principal.user_id,
        decision=body.decision.value,
        note=body.note,
    )
    background_tasks.add_task(container.pipeline.resume, dropoff_id, outcome.resume_payload)
    return ReviewDecisionResponse(status=DropoffStatus(outcome.dropoff.status.value))


@router.post(
    "/companies",
    status_code=status.HTTP_201_CREATED,
    response_model=CompanyResponse,
    responses=PROBLEM_RESPONSES,
)
async def create_company(
    body: CompanyCreateRequest,
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
) -> CompanyResponse:
    """Create a producer, brand owner, importer, or PRO tenant (admin)."""
    company = await container.create_company_use_case().execute(
        name=body.name,
        kind=DomainCompanyKind(body.kind.value),
    )
    return CompanyResponse(
        id=company.id,
        name=company.name,
        kind=CompanyKind(company.kind.value),
        created_at=company.created_at,
    )


@router.post(
    "/brand-users",
    status_code=status.HTTP_201_CREATED,
    response_model=BrandUserResponse,
    responses=PROBLEM_RESPONSES,
)
async def create_brand_user(
    body: BrandUserCreateRequest,
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
) -> BrandUserResponse:
    """Create a brand/PRO user account scoped to a company with Argon2 password hashing."""
    user = await container.create_brand_user_use_case().execute(
        company_id=body.company_id,
        email=body.email,
        display_name=body.display_name,
        password=body.password,
    )
    assert user.company_id is not None and user.email is not None
    return BrandUserResponse(
        id=user.id,
        company_id=user.company_id,
        email=user.email,
        display_name=user.display_name,
        created_at=datetime.now(UTC),
    )


@router.get("/bins", response_model=BinForecastListResponse, responses=PROBLEM_RESPONSES)
async def list_admin_bins(
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    due_only: Annotated[bool, Query(description="Return only shops due within 24 h")] = False,
) -> BinForecastListResponse:
    """Return approved shop bin fill levels and 24h EWMA pickup forecasts (FR-PICK-01)."""
    overview = await container.get_bin_forecasts_use_case().execute(due_only=due_only)
    return BinForecastListResponse(
        total_shops=overview.total_shops,
        due_count=overview.due_count,
        items=[
            BinForecastItem(
                shop_id=item.shop_id,
                shop_code=item.shop_code,
                shop_name=item.shop_name,
                thana=item.thana,
                lat=item.lat,
                lng=item.lng,
                bin_capacity_kg=item.bin_capacity_kg,
                bin_current_kg=item.bin_current_kg,
                fill_pct=item.fill_pct,
                ewma_daily_kg=item.ewma_daily_kg,
                projected_24h_kg=item.projected_24h_kg,
                projected_24h_fill_pct=item.projected_24h_fill_pct,
                hours_to_threshold=item.hours_to_threshold,
                due_for_pickup=item.due_for_pickup,
            )
            for item in overview.items
        ],
        generated_at=overview.generated_at,
    )
