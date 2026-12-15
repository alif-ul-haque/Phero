"""Admin overview, shop approval, review queue, and brand account stubs (OpenAPI v0)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, status

from phero.presentation.api.v1._stubs import (
    STUB_HASH,
    STUB_HELD_DROPOFF_ID,
    STUB_PREV_HASH,
    sample_dropoff_detail,
    sample_shop,
)
from phero.presentation.deps import optional_bearer_token
from phero.presentation.schemas.common import (
    PROBLEM_RESPONSES,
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
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> AdminOverviewResponse:
    """Return counts requiring admin attention and the latest ledger head."""
    return AdminOverviewResponse(
        pending_shops=2,
        held_reviews=1,
        payout_failures=0,
        verified_kg_today=Decimal("84.600"),
        latest_ledger=LedgerRefItem(
            seq=24881,
            event=LedgerEventType.DROPOFF_ACCEPTED,
            prev_hash=STUB_PREV_HASH,
            hash=STUB_HASH,
        ),
    )


@router.get("/shops", response_model=ShopListResponse, responses=PROBLEM_RESPONSES)
async def list_admin_shops(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    status_filter: Annotated[ShopStatus | None, Query(alias="status")] = ShopStatus.PENDING,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> ShopListResponse:
    """List shops filtered by approval status for the admin queue."""
    _ = (limit, cursor)
    return ShopListResponse(
        items=[sample_shop(status=status_filter or ShopStatus.PENDING)],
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
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> ShopDecisionResponse:
    """Approve or reject a pending partner shop application."""
    new_status = (
        ShopStatus.APPROVED if body.decision == ReviewDecision.APPROVE else ShopStatus.REJECTED
    )
    return ShopDecisionResponse(
        id=shop_id,
        code="S-031",
        status=new_status,
        decided_at=datetime.now(UTC),
    )


@router.get("/reviews", response_model=ReviewQueueResponse, responses=PROBLEM_RESPONSES)
async def list_reviews(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> ReviewQueueResponse:
    """List held drop-offs awaiting human-in-the-loop admin review."""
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
    """Approve or reject a held drop-off and resume the paused agent graph."""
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
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> CompanyResponse:
    """Create a producer, brand owner, importer, or PRO tenant."""
    return CompanyResponse(
        id=uuid4(),
        name=body.name,
        kind=body.kind,
        created_at=datetime.now(UTC),
    )


@router.post(
    "/brand-users",
    status_code=status.HTTP_201_CREATED,
    response_model=BrandUserResponse,
    responses=PROBLEM_RESPONSES,
)
async def create_brand_user(
    body: BrandUserCreateRequest,
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> BrandUserResponse:
    """Create a brand/PRO user account scoped to a company."""
    return BrandUserResponse(
        id=uuid4(),
        company_id=body.company_id,
        email=body.email,
        display_name=body.display_name,
        created_at=datetime.now(UTC),
    )
