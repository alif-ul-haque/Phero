"""Logistics ports for bin EWMA forecasting and pickup route optimization (BE-15/BE-16)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

from phero.application.ports.network import ShopRecord
from phero.domain.services.pickup_routing import RouteStopDemand
from phero.domain.values import DestinationKind, EprCategory, Kg, PackType, Taka


@dataclass(frozen=True, slots=True)
class ShopDailyHistoryRow:
    """Approved partner shop paired with its Asia/Dhaka daily verified kg history."""

    shop: ShopRecord
    daily_kg_by_day: dict[date, Decimal]


@dataclass(frozen=True, slots=True)
class VehicleRecord:
    """Pickup van with carrying capacity and depot GPS coordinates."""

    id: UUID
    name: str
    capacity_kg: Kg
    depot_lat: float
    depot_lng: float


@dataclass(frozen=True, slots=True)
class DestinationRecord:
    """Recycler or energy-recovery destination facility."""

    id: UUID
    name: str
    kind: DestinationKind
    lat: float
    lng: float
    accepts: tuple[PackType, ...]
    price_bdt_per_kg: Taka


@dataclass(frozen=True, slots=True)
class PickupStopRecord:
    """Persisted stop on a pickup route tracking collection and EoL delivery custody."""

    id: UUID
    route_id: UUID
    shop_id: UUID
    shop_code: str
    shop_name: str
    thana: str
    lat: float
    lng: float
    stop_order: int
    planned_kg: Kg
    collected_kg: Kg | None = None
    destination_id: UUID | None = None
    epr_category: EprCategory | None = None
    picked_at: datetime | None = None
    delivered_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class PickupRouteRecord:
    """Persisted planned, in-progress, or completed van pickup route."""

    id: UUID
    vehicle_id: UUID
    vehicle_name: str
    status: str
    planned_at: datetime
    solver: str
    solve_ms: int
    distance_km: Decimal
    stops_metadata: list[dict[str, Any]]
    pickups: list[PickupStopRecord]


@dataclass(frozen=True, slots=True)
class RoutePlanSolution:
    """Result returned by a RouteSolver implementation."""

    ordered_stops: list[RouteStopDemand]
    distance_km: Decimal
    solver: str
    solve_ms: int


class LogisticsQueryRepository(Protocol):
    """Read-only queries supporting bin fill forecasts (BE-15) and pickup planning (BE-16)."""

    async def list_approved_shops_daily_history(
        self,
        *,
        since_utc: datetime,
    ) -> list[ShopDailyHistoryRow]: ...


class RouteSolver(Protocol):
    """Port for solving capacitated pickup routes (OR-Tools CVRP + nearest-neighbour fallback)."""

    def solve(
        self,
        *,
        depot_lat: float,
        depot_lng: float,
        capacity_kg: Decimal,
        stops: list[RouteStopDemand],
    ) -> RoutePlanSolution: ...


class PickupRepository(Protocol):
    """Port for vehicles, destinations, pickup routes, and pickup custody updates."""

    async def list_vehicles(self) -> list[VehicleRecord]: ...

    async def list_destinations(self) -> list[DestinationRecord]: ...

    async def save_route(self, route: PickupRouteRecord) -> PickupRouteRecord: ...

    async def list_routes(self, *, limit: int = 20) -> list[PickupRouteRecord]: ...

    async def get_pickup(self, pickup_id: UUID) -> PickupStopRecord | None: ...

    async def mark_collected(
        self,
        pickup_id: UUID,
        *,
        collected_kg: Kg,
        picked_at: datetime,
    ) -> PickupStopRecord: ...

    async def mark_delivered(
        self,
        pickup_id: UUID,
        *,
        destination_id: UUID,
        epr_category: EprCategory,
        delivered_at: datetime,
    ) -> tuple[PickupStopRecord, bool]: ...
