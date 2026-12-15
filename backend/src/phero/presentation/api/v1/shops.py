"""Shop registration and self-lookup endpoints (OpenAPI v0 stubs; wired in BE-04)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, status

from phero.presentation.api.v1._stubs import sample_shop
from phero.presentation.deps import optional_bearer_token
from phero.presentation.schemas.common import PROBLEM_RESPONSES, ShopStatus
from phero.presentation.schemas.shops import ShopCreateRequest, ShopResponse

router = APIRouter(prefix="/shops", tags=["shops"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ShopResponse,
    responses=PROBLEM_RESPONSES,
)
async def apply_shop(body: ShopCreateRequest) -> ShopResponse:
    """Public shop application; newly registered shops start as pending."""
    return ShopResponse(
        id=uuid4(),
        code="S-031",
        name=body.name,
        owner_name=body.owner_name,
        phone=body.phone,
        thana=body.thana,
        address=body.address,
        lat=body.lat,
        lng=body.lng,
        status=ShopStatus.PENDING,
        bin_capacity_kg=Decimal("50.000"),
        bin_current_kg=Decimal("0.000"),
        bin_fill_pct=Decimal("0.0"),
        commission_bdt_per_kg=Decimal("3.00"),
        applied_at=datetime.now(UTC),
        approved_at=None,
    )


@router.get("/me", response_model=ShopResponse, responses=PROBLEM_RESPONSES)
async def get_my_shop(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> ShopResponse:
    """Return the signed-in shopkeeper's shop details, approval status, and bin fill."""
    return sample_shop()
