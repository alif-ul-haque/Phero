"""Pickup route planning and custody completion use cases (BE-16, FR-PICK-02..04, AT-14)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from phero.application.ports.logistics import (
    LogisticsQueryRepository,
    PickupRepository,
    PickupRouteRecord,
    PickupStopRecord,
    RouteSolver,
)
from phero.application.ports.uow import UnitOfWork
from phero.application.use_cases.bins import GetBinForecasts
from phero.domain.errors import ConflictError, NotFoundError, ValidationError
from phero.domain.model.ledger import LedgerEvent
from phero.domain.services.pickup_routing import (
    DestinationOption,
    RouteStopDemand,
    StreamDestinationAssignment,
    select_destination_for_stream,
)
from phero.domain.values import EprCategory, Kg, LedgerEventType, PackType

_ROUTED_STREAMS: tuple[PackType, ...] = (PackType.PET, PackType.MONO_FILM, PackType.MULTILAYER)


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class PlannedRouteResult:
    """Persisted pickup route paired with per-stream EoL destination assignments."""

    route: PickupRouteRecord
    stream_destinations: list[StreamDestinationAssignment]


@dataclass(frozen=True, slots=True)
class CustodyActionResult:
    """Result of collecting or delivering a pickup stop with appended ledger metadata."""

    pickup: PickupStopRecord
    ledger_seq: int
    ledger_hash: str
    route_completed: bool


class PlanPickupRoute:
    """Plan a capacitated pickup route for due shops and assign EoL destinations per stream."""

    def __init__(
        self,
        *,
        logistics_query_repo: LogisticsQueryRepository,
        pickup_repo: PickupRepository,
        route_solver: RouteSolver,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._bins_uc = GetBinForecasts(logistics_query_repo=logistics_query_repo, clock=clock)
        self._pickup_repo = pickup_repo
        self._solver = route_solver
        self._clock = clock

    async def execute(
        self,
        *,
        vehicle_id: UUID | None = None,
        shop_ids: list[UUID] | None = None,
    ) -> PlannedRouteResult:
        vehicles = await self._pickup_repo.list_vehicles()
        if not vehicles:
            raise ValidationError("No pickup vehicles are configured.", code="NO_VEHICLES")
        if vehicle_id is not None:
            vehicle = next((v for v in vehicles if v.id == vehicle_id), None)
            if vehicle is None:
                raise NotFoundError("Vehicle not found.")
        else:
            vehicle = max(vehicles, key=lambda v: v.capacity_kg.value)

        bins_overview = await self._bins_uc.execute(due_only=(shop_ids is None))
        if shop_ids is not None:
            wanted = set(shop_ids)
            selected_bins = [b for b in bins_overview.items if b.shop_id in wanted]
        else:
            selected_bins = bins_overview.items

        if not selected_bins:
            raise ValidationError(
                "No eligible shops are due for pickup.",
                code="NO_SHOPS_DUE",
            )

        candidate_stops = [
            RouteStopDemand(
                shop_id=b.shop_id,
                shop_code=b.shop_code,
                shop_name=b.shop_name,
                thana=b.thana,
                lat=b.lat,
                lng=b.lng,
                demand_kg=max(b.bin_current_kg, Decimal("0.500")),
            )
            for b in selected_bins
        ]
        solution = self._solver.solve(
            depot_lat=vehicle.depot_lat,
            depot_lng=vehicle.depot_lng,
            capacity_kg=vehicle.capacity_kg.value,
            stops=candidate_stops,
        )
        if not solution.ordered_stops:
            raise ValidationError(
                "Vehicle capacity is too small to fit any selected shop bin.",
                code="CAPACITY_EXCEEDED",
            )

        destinations = await self._pickup_repo.list_destinations()
        dest_options = [
            DestinationOption(
                id=d.id,
                name=d.name,
                kind=d.kind,
                lat=d.lat,
                lng=d.lng,
                accepts=d.accepts,
                price_bdt_per_kg=d.price_bdt_per_kg.value,
            )
            for d in destinations
        ]
        last_stop = solution.ordered_stops[-1]
        stream_assignments: list[StreamDestinationAssignment] = []
        for pack_type in _ROUTED_STREAMS:
            chosen = select_destination_for_stream(
                pack_type,
                origin_lat=last_stop.lat,
                origin_lng=last_stop.lng,
                destinations=dest_options,
            )
            if chosen is not None:
                stream_assignments.append(chosen)

        default_dest_id = stream_assignments[0].destination_id if stream_assignments else None
        route_id = uuid4()
        now = self._clock()

        pickups = [
            PickupStopRecord(
                id=uuid4(),
                route_id=route_id,
                shop_id=stop.shop_id,
                shop_code=stop.shop_code,
                shop_name=stop.shop_name,
                thana=stop.thana,
                lat=stop.lat,
                lng=stop.lng,
                stop_order=idx,
                planned_kg=Kg(stop.demand_kg),
                destination_id=default_dest_id,
            )
            for idx, stop in enumerate(solution.ordered_stops, start=1)
        ]
        stops_metadata: list[dict[str, Any]] = [
            {
                "pack_type": a.pack_type.value,
                "destination_id": str(a.destination_id),
                "destination_name": a.destination_name,
                "destination_kind": a.destination_kind.value,
                "distance_km": str(a.distance_km),
                "price_bdt_per_kg": str(a.price_bdt_per_kg),
            }
            for a in stream_assignments
        ]

        route = PickupRouteRecord(
            id=route_id,
            vehicle_id=vehicle.id,
            vehicle_name=vehicle.name,
            status="planned",
            planned_at=now,
            solver=solution.solver,
            solve_ms=solution.solve_ms,
            distance_km=solution.distance_km,
            stops_metadata=stops_metadata,
            pickups=pickups,
        )
        saved = await self._pickup_repo.save_route(route)
        return PlannedRouteResult(route=saved, stream_destinations=stream_assignments)


class ListPickupRoutes:
    """List planned, in-progress, and completed pickup routes."""

    def __init__(self, *, pickup_repo: PickupRepository) -> None:
        self._pickup_repo = pickup_repo

    async def execute(self, *, limit: int = 20) -> list[PickupRouteRecord]:
        return await self._pickup_repo.list_routes(limit=limit)


class CollectPickup:
    """Mark a pickup stop collected, reset shop bin to 0 kg, and log PICKUP_COLLECTED."""

    def __init__(
        self,
        *,
        pickup_repo: PickupRepository,
        uow_factory: Callable[[], UnitOfWork],
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._pickup_repo = pickup_repo
        self._uow_factory = uow_factory
        self._clock = clock

    async def execute(self, *, pickup_id: UUID, collected_kg: Decimal) -> CustodyActionResult:
        existing = await self._pickup_repo.get_pickup(pickup_id)
        if existing is None:
            raise NotFoundError("Pickup stop not found.")
        if existing.picked_at is not None:
            raise ConflictError(
                "This pickup stop has already been collected.",
                code="PICKUP_ALREADY_COLLECTED",
            )
        kg = Kg(collected_kg)
        now = self._clock()
        updated = await self._pickup_repo.mark_collected(
            pickup_id,
            collected_kg=kg,
            picked_at=now,
        )
        async with self._uow_factory() as uow:
            entry = await uow.ledger.append(
                LedgerEvent(
                    event_type=LedgerEventType.PICKUP_COLLECTED,
                    entity_type="pickup",
                    entity_id=updated.id,
                    payload={
                        "route_id": str(updated.route_id),
                        "shop_id": str(updated.shop_id),
                        "shop_code": updated.shop_code,
                        "collected_kg": str(kg),
                        "stop_order": updated.stop_order,
                    },
                )
            )
            await uow.commit()
        return CustodyActionResult(
            pickup=updated,
            ledger_seq=entry.seq,
            ledger_hash=entry.hash,
            route_completed=False,
        )


class DeliverPickup:
    """Mark a collected pickup delivered to an EoL facility and log BATCH_DELIVERED."""

    def __init__(
        self,
        *,
        pickup_repo: PickupRepository,
        uow_factory: Callable[[], UnitOfWork],
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._pickup_repo = pickup_repo
        self._uow_factory = uow_factory
        self._clock = clock

    async def execute(
        self,
        *,
        pickup_id: UUID,
        destination_id: UUID,
        epr_category: EprCategory,
    ) -> CustodyActionResult:
        existing = await self._pickup_repo.get_pickup(pickup_id)
        if existing is None:
            raise NotFoundError("Pickup stop not found.")
        if existing.picked_at is None:
            raise ConflictError(
                "Pickup stop must be collected before delivery.",
                code="PICKUP_NOT_COLLECTED",
            )
        if existing.delivered_at is not None:
            raise ConflictError(
                "This pickup stop has already been delivered.",
                code="PICKUP_ALREADY_DELIVERED",
            )
        destinations = await self._pickup_repo.list_destinations()
        destination = next((d for d in destinations if d.id == destination_id), None)
        if destination is None:
            raise NotFoundError("Destination not found.")

        now = self._clock()
        updated, route_completed = await self._pickup_repo.mark_delivered(
            pickup_id,
            destination_id=destination_id,
            epr_category=epr_category,
            delivered_at=now,
        )
        delivered_kg = updated.collected_kg or updated.planned_kg
        async with self._uow_factory() as uow:
            entry = await uow.ledger.append(
                LedgerEvent(
                    event_type=LedgerEventType.BATCH_DELIVERED,
                    entity_type="pickup",
                    entity_id=updated.id,
                    payload={
                        "route_id": str(updated.route_id),
                        "shop_code": updated.shop_code,
                        "destination_id": str(destination.id),
                        "destination_kind": destination.kind.value,
                        "epr_category": epr_category.value,
                        "delivered_kg": str(delivered_kg),
                    },
                )
            )
            await uow.commit()
        return CustodyActionResult(
            pickup=updated,
            ledger_seq=entry.seq,
            ledger_hash=entry.hash,
            route_completed=route_completed,
        )
