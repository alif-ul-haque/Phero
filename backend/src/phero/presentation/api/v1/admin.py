"""Admin endpoints: overview, shop approvals, review queue/decisions, and accounts."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from phero.application.ports.auth import Principal
from phero.application.ports.logistics import PickupRouteRecord, PickupStopRecord
from phero.container import Container
from phero.domain.values import CompanyKind as DomainCompanyKind
from phero.domain.values import EprCategory as DomainEprCategory
from phero.domain.values import ShopStatus as DomainShopStatus
from phero.domain.values import UserRole
from phero.presentation.api.v1.dropoffs import map_dropoff_detail_response
from phero.presentation.api.v1.shops import map_shop_response
from phero.presentation.deps import get_container, require_roles
from phero.presentation.schemas.common import (
    PROBLEM_RESPONSES,
    CompanyKind,
    DestinationKind,
    DropoffStatus,
    EprCategory,
    LedgerEventType,
    PackType,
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
    PickupCollectRequest,
    PickupCustodyResponse,
    PickupDeliverRequest,
    PickupRouteListResponse,
    PickupRouteResponse,
    PickupStopItem,
    RoutePlanRequest,
    ShopDecisionRequest,
    ShopDecisionResponse,
    ShopListResponse,
    StreamDestinationItem,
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


def _map_pickup_stop(stop: PickupStopRecord) -> PickupStopItem:
    return PickupStopItem(
        id=stop.id,
        route_id=stop.route_id,
        shop_id=stop.shop_id,
        shop_code=stop.shop_code,
        shop_name=stop.shop_name,
        thana=stop.thana,
        lat=stop.lat,
        lng=stop.lng,
        stop_order=stop.stop_order,
        planned_kg=stop.planned_kg.value,
        collected_kg=stop.collected_kg.value if stop.collected_kg is not None else None,
        destination_id=stop.destination_id,
        epr_category=EprCategory(stop.epr_category.value) if stop.epr_category else None,
        picked_at=stop.picked_at,
        delivered_at=stop.delivered_at,
    )


def _map_pickup_route(route: PickupRouteRecord) -> PickupRouteResponse:
    return PickupRouteResponse(
        id=route.id,
        vehicle_id=route.vehicle_id,
        vehicle_name=route.vehicle_name,
        status=route.status,
        planned_at=route.planned_at,
        solver=route.solver,
        solve_ms=route.solve_ms,
        distance_km=route.distance_km,
        stream_destinations=[
            StreamDestinationItem(
                pack_type=PackType(str(item["pack_type"])),
                destination_id=UUID(str(item["destination_id"])),
                destination_name=str(item["destination_name"]),
                destination_kind=DestinationKind(str(item["destination_kind"])),
                distance_km=Decimal(str(item["distance_km"])),
                price_bdt_per_kg=Decimal(str(item["price_bdt_per_kg"])),
            )
            for item in route.stops_metadata
        ],
        pickups=[_map_pickup_stop(stop) for stop in route.pickups],
    )


@router.post(
    "/routes/plan",
    status_code=status.HTTP_201_CREATED,
    response_model=PickupRouteResponse,
    responses=PROBLEM_RESPONSES,
)
async def plan_pickup_route(
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    body: RoutePlanRequest | None = None,
) -> PickupRouteResponse:
    """Plan a capacitated van pickup route and EoL destinations per stream (FR-PICK-02/03)."""
    req = body or RoutePlanRequest()
    planned = await container.plan_pickup_route_use_case().execute(
        vehicle_id=req.vehicle_id,
        shop_ids=req.shop_ids,
    )
    return _map_pickup_route(planned.route)


@router.get("/routes", response_model=PickupRouteListResponse, responses=PROBLEM_RESPONSES)
async def list_pickup_routes(
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PickupRouteListResponse:
    """List planned, in-progress, and completed pickup routes."""
    routes = await container.list_pickup_routes_use_case().execute(limit=limit)
    return PickupRouteListResponse(items=[_map_pickup_route(r) for r in routes])


@router.post(
    "/pickups/{pickup_id}/collect",
    response_model=PickupCustodyResponse,
    responses=PROBLEM_RESPONSES,
)
async def collect_pickup(
    pickup_id: UUID,
    body: PickupCollectRequest,
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
) -> PickupCustodyResponse:
    """Mark a stop collected, reset shop bin to 0 kg, and log PICKUP_COLLECTED (FR-PICK-04)."""
    result = await container.collect_pickup_use_case().execute(
        pickup_id=pickup_id,
        collected_kg=body.collected_kg,
    )
    return PickupCustodyResponse(
        pickup=_map_pickup_stop(result.pickup),
        ledger_seq=result.ledger_seq,
        ledger_hash=result.ledger_hash,
        route_completed=result.route_completed,
    )


@router.post(
    "/pickups/{pickup_id}/deliver",
    response_model=PickupCustodyResponse,
    responses=PROBLEM_RESPONSES,
)
async def deliver_pickup(
    pickup_id: UUID,
    body: PickupDeliverRequest,
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
) -> PickupCustodyResponse:
    """Mark a collected stop delivered to EoL facility and log BATCH_DELIVERED (FR-PICK-04)."""
    result = await container.deliver_pickup_use_case().execute(
        pickup_id=pickup_id,
        destination_id=body.destination_id,
        epr_category=DomainEprCategory(body.epr_category.value),
    )
    return PickupCustodyResponse(
        pickup=_map_pickup_stop(result.pickup),
        ledger_seq=result.ledger_seq,
        ledger_hash=result.ledger_hash,
        route_completed=result.route_completed,
    )
