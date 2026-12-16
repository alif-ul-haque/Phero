"""Admin endpoints: shop approvals & accounts wired (BE-04); overview/reviews stubbed."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from phero.application.ports.auth import Principal
from phero.container import Container
from phero.domain.values import CompanyKind as DomainCompanyKind
from phero.domain.values import ShopStatus as DomainShopStatus
from phero.domain.values import UserRole
from phero.presentation.api.v1._stubs import (
    STUB_HELD_DROPOFF_ID,
    sample_dropoff_detail,
)
from phero.presentation.api.v1.shops import map_shop_response
from phero.presentation.deps import get_container, optional_bearer_token, require_roles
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
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> ReviewQueueResponse:
    """List held drop-offs awaiting human-in-the-loop admin review (wired in BE-08)."""
    _ = (limit, cursor)
    return ReviewQueueResponse(
        items=[sample_dropoff_detail(STUB_HELD_DROPOFF_ID, held=True)],
        next_cursor=None,
    )


@router.post(
    "/reviews/{dropoff_id}",
    response_model=ReviewDecisionResponse,
    responses=PROBLEM_RESPONSES,
)
async def decide_review(
    dropoff_id: UUID,
    body: ReviewDecisionRequest,
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> ReviewDecisionResponse:
    """Approve or reject a held drop-off and resume the paused agent graph (wired in BE-08)."""
    _ = dropoff_id
    new_status = (
        DropoffStatus.APPROVED
        if body.decision == ReviewDecision.APPROVE
        else DropoffStatus.REJECTED
    )
    return ReviewDecisionResponse(status=new_status)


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
