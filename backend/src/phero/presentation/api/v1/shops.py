"""Shop registration and self-lookup endpoints wired to BE-04 use cases (FR-SHOP-01/02/05)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from phero.application.ports.auth import Principal
from phero.application.ports.network import ShopRecord
from phero.application.use_cases.network import ApplyShopInput
from phero.container import Container
from phero.domain.values import UserRole
from phero.presentation.deps import get_container, require_roles
from phero.presentation.schemas.common import PROBLEM_RESPONSES, ShopStatus
from phero.presentation.schemas.shops import ShopCreateRequest, ShopResponse

router = APIRouter(prefix="/shops", tags=["shops"])


def map_shop_response(shop: ShopRecord) -> ShopResponse:
    """Convert a ShopRecord into the HTTP ShopResponse schema."""
    return ShopResponse(
        id=shop.id,
        code=shop.code,
        name=shop.name,
        owner_name=shop.owner_name,
        phone=shop.phone,
        thana=shop.thana,
        address=shop.address,
        lat=shop.lat,
        lng=shop.lng,
        status=ShopStatus(shop.status.value),
        bin_capacity_kg=shop.bin_capacity_kg.value,
        bin_current_kg=shop.bin_current_kg.value,
        bin_fill_pct=shop.bin_fill_pct,
        commission_bdt_per_kg=shop.commission_bdt_per_kg.value,
        applied_at=shop.applied_at,
        approved_at=shop.approved_at,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ShopResponse,
    responses=PROBLEM_RESPONSES,
)
async def apply_shop(
    body: ShopCreateRequest,
    container: Annotated[Container, Depends(get_container)],
) -> ShopResponse:
    """Public shop application; newly registered shops start as pending (FR-SHOP-01)."""
    shop = await container.apply_shop_use_case().execute(
        ApplyShopInput(
            name=body.name,
            owner_name=body.owner_name,
            phone=body.phone,
            thana=body.thana,
            address=body.address,
            lat=body.lat,
            lng=body.lng,
        )
    )
    return map_shop_response(shop)


@router.get("/me", response_model=ShopResponse, responses=PROBLEM_RESPONSES)
async def get_my_shop(
    principal: Annotated[Principal, Depends(require_roles(UserRole.SHOPKEEPER))],
    container: Annotated[Container, Depends(get_container)],
) -> ShopResponse:
    """Return the signed-in shopkeeper's shop details, approval status, and bin fill."""
    shop = await container.get_my_shop_use_case().execute(principal)
    return map_shop_response(shop)
