"""In-memory fake implementing LogisticsQueryRepository (BE-15)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from phero.application.ports.logistics import (
    DestinationRecord,
    PickupRouteRecord,
    PickupStopRecord,
    ShopDailyHistoryRow,
    VehicleRecord,
)
from phero.domain.errors import NotFoundError
from phero.domain.values import (
    DestinationKind,
    DropoffStatus,
    EprCategory,
    Kg,
    PackType,
    ShopStatus,
    Taka,
)
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.network import FakeShopRepository

DEMO_VEHICLE_ID = UUID("00000000-0000-4000-8000-000000000501")
DEMO_RECYCLER_ID = UUID("00000000-0000-4000-8000-000000000601")
DEMO_ENERGY_DEST_ID = UUID("00000000-0000-4000-8000-000000000602")

_DHAKA_TZ = timezone(timedelta(hours=6))
_KG_QUANT = Decimal("0.001")
_VERIFIED_STATUSES = {DropoffStatus.APPROVED, DropoffStatus.PAID}


class FakeLogisticsQueryRepository:
    """In-memory bin history query fake mirroring SqlAlchemyLogisticsQueryRepository."""

    def __init__(
        self,
        *,
        shops: FakeShopRepository,
        dropoffs: FakeDropoffRepository,
    ) -> None:
        self._shops = shops
        self._dropoffs = dropoffs

    async def list_approved_shops_daily_history(
        self,
        *,
        since_utc: datetime,
    ) -> list[ShopDailyHistoryRow]:
        approved_shops = await self._shops.list_by_status(status=ShopStatus.APPROVED, limit=1000)
        approved_shops.sort(key=lambda s: s.code)
        by_shop: dict[UUID, dict[date, Decimal]] = {shop.id: {} for shop in approved_shops}

        for dropoff in self._dropoffs.list_all():
            if dropoff.shop_id not in by_shop or dropoff.status not in _VERIFIED_STATUSES:
                continue
            ts = dropoff.decided_at or dropoff.received_at
            if ts < since_utc:
                continue
            day = ts.astimezone(_DHAKA_TZ).date()
            prev = by_shop[dropoff.shop_id].get(day, Decimal("0.000"))
            by_shop[dropoff.shop_id][day] = (prev + dropoff.typed_kg.value).quantize(
                _KG_QUANT, rounding=ROUND_HALF_UP
            )

        return [
            ShopDailyHistoryRow(shop=shop, daily_kg_by_day=by_shop[shop.id])
            for shop in approved_shops
        ]


class FakePickupRepository:
    """In-memory fake implementing PickupRepository and resetting FakeShopRepository bins."""

    def __init__(self, *, shops: FakeShopRepository) -> None:
        self._shops = shops
        self._vehicles: list[VehicleRecord] = []
        self._destinations: list[DestinationRecord] = []
        self._routes: dict[UUID, PickupRouteRecord] = {}
        self._pickups: dict[UUID, PickupStopRecord] = {}

    @classmethod
    def with_demo_fleet(cls, *, shops: FakeShopRepository) -> FakePickupRepository:
        repo = cls(shops=shops)
        repo._vehicles.append(
            VehicleRecord(
                id=DEMO_VEHICLE_ID,
                name="Mirpur Van 1",
                capacity_kg=Kg(Decimal("350.000")),
                depot_lat=23.8050,
                depot_lng=90.3670,
            )
        )
        repo._destinations.extend(
            [
                DestinationRecord(
                    id=DEMO_RECYCLER_ID,
                    name="Dhaka PET & Mono Recycler",
                    kind=DestinationKind.RECYCLER,
                    lat=23.7900,
                    lng=90.3550,
                    accepts=(PackType.PET, PackType.MONO_FILM, PackType.RIGID_OTHER),
                    price_bdt_per_kg=Taka(Decimal("24.00")),
                ),
                DestinationRecord(
                    id=DEMO_ENERGY_DEST_ID,
                    name="Gazipur Cement Kiln Co-Processing",
                    kind=DestinationKind.ENERGY_RECOVERY,
                    lat=23.9500,
                    lng=90.4000,
                    accepts=(PackType.MULTILAYER, PackType.OTHER),
                    price_bdt_per_kg=Taka(Decimal("8.00")),
                ),
            ]
        )
        return repo

    async def list_vehicles(self) -> list[VehicleRecord]:
        return list(self._vehicles)

    async def list_destinations(self) -> list[DestinationRecord]:
        return list(self._destinations)

    async def save_route(self, route: PickupRouteRecord) -> PickupRouteRecord:
        self._routes[route.id] = route
        for stop in route.pickups:
            self._pickups[stop.id] = stop
        return route

    async def list_routes(self, *, limit: int = 20) -> list[PickupRouteRecord]:
        routes = sorted(self._routes.values(), key=lambda r: r.planned_at, reverse=True)
        out: list[PickupRouteRecord] = []
        for route in routes[:limit]:
            fresh_stops = sorted(
                (p for p in self._pickups.values() if p.route_id == route.id),
                key=lambda s: s.stop_order,
            )
            out.append(replace(route, pickups=fresh_stops))
        return out

    async def get_pickup(self, pickup_id: UUID) -> PickupStopRecord | None:
        return self._pickups.get(pickup_id)

    async def mark_collected(
        self,
        pickup_id: UUID,
        *,
        collected_kg: Kg,
        picked_at: datetime,
    ) -> PickupStopRecord:
        stop = self._pickups.get(pickup_id)
        if stop is None:
            raise NotFoundError("Pickup stop not found.")
        updated = replace(stop, collected_kg=collected_kg, picked_at=picked_at)
        self._pickups[pickup_id] = updated

        shop = self._shops._shops.get(stop.shop_id)
        if shop is not None:
            self._shops._shops[stop.shop_id] = replace(shop, bin_current_kg=Kg(Decimal("0.000")))

        route = self._routes.get(stop.route_id)
        if route is not None and route.status == "planned":
            self._routes[stop.route_id] = replace(route, status="in_progress")
        return updated

    async def mark_delivered(
        self,
        pickup_id: UUID,
        *,
        destination_id: UUID,
        epr_category: EprCategory,
        delivered_at: datetime,
    ) -> tuple[PickupStopRecord, bool]:
        stop = self._pickups.get(pickup_id)
        if stop is None:
            raise NotFoundError("Pickup stop not found.")
        updated = replace(
            stop,
            destination_id=destination_id,
            epr_category=epr_category,
            delivered_at=delivered_at,
        )
        self._pickups[pickup_id] = updated

        route_stops = [p for p in self._pickups.values() if p.route_id == stop.route_id]
        route_completed = all(p.delivered_at is not None for p in route_stops)
        if route_completed and stop.route_id in self._routes:
            self._routes[stop.route_id] = replace(self._routes[stop.route_id], status="completed")
        return updated, route_completed
