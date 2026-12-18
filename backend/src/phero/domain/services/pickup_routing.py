"""Pure Haversine distance, EoL destination selection, and CVRP fallback solver (BE-16)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from phero.domain.services.epr_progress import destination_for_pack_type
from phero.domain.values import DestinationKind, PackType

_EARTH_RADIUS_KM = 6371.0088
_DIST_QUANT = Decimal("0.01")
_DEFAULT_TRANSPORT_COST_PER_KG_KM = Decimal("0.50")


@dataclass(frozen=True, slots=True)
class RouteStopDemand:
    """Candidate shop stop with coordinates and planned pickup load in kg."""

    shop_id: UUID
    shop_code: str
    shop_name: str
    thana: str
    lat: float
    lng: float
    demand_kg: Decimal


@dataclass(frozen=True, slots=True)
class DestinationOption:
    """Recycler or energy-recovery facility accepting one or more packaging streams."""

    id: UUID
    name: str
    kind: DestinationKind
    lat: float
    lng: float
    accepts: tuple[PackType, ...]
    price_bdt_per_kg: Decimal


@dataclass(frozen=True, slots=True)
class StreamDestinationAssignment:
    """Selected end-of-life destination for a packaging stream (FR-PICK-03)."""

    pack_type: PackType
    destination_id: UUID
    destination_name: str
    destination_kind: DestinationKind
    distance_km: Decimal
    price_bdt_per_kg: Decimal


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> Decimal:
    """Compute great-circle distance in km quantized to 2 decimal places."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return Decimal(str(_EARTH_RADIUS_KM * c)).quantize(_DIST_QUANT, rounding=ROUND_HALF_UP)


def _haversine_raw(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    return _EARTH_RADIUS_KM * 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def select_destination_for_stream(
    pack_type: PackType,
    *,
    origin_lat: float,
    origin_lng: float,
    destinations: list[DestinationOption],
    transport_cost_per_kg_km: Decimal = _DEFAULT_TRANSPORT_COST_PER_KG_KM,
) -> StreamDestinationAssignment | None:
    """Select best EoL destination by stream acceptance, preferred kind, price, and distance."""
    accepting = [dest for dest in destinations if pack_type in dest.accepts]
    if not accepting:
        return None
    preferred_kind = destination_for_pack_type(pack_type)
    preferred = [dest for dest in accepting if dest.kind == preferred_kind]
    pool = preferred or accepting

    def _rank(dest: DestinationOption) -> tuple[Decimal, Decimal, str]:
        dist = haversine_km(origin_lat, origin_lng, dest.lat, dest.lng)
        net_score = dest.price_bdt_per_kg - dist * transport_cost_per_kg_km
        return (-net_score, dist, dest.name)

    best = min(pool, key=_rank)
    best_dist = haversine_km(origin_lat, origin_lng, best.lat, best.lng)
    return StreamDestinationAssignment(
        pack_type=pack_type,
        destination_id=best.id,
        destination_name=best.name,
        destination_kind=best.kind,
        distance_km=best_dist,
        price_bdt_per_kg=best.price_bdt_per_kg,
    )


def route_distance_km(
    *,
    depot_lat: float,
    depot_lng: float,
    ordered_stops: list[RouteStopDemand],
) -> Decimal:
    """Compute round-trip depot -> stops -> depot distance in km (2 decimal places)."""
    if not ordered_stops:
        return Decimal("0.00")
    total = _haversine_raw(depot_lat, depot_lng, ordered_stops[0].lat, ordered_stops[0].lng)
    for idx in range(len(ordered_stops) - 1):
        a = ordered_stops[idx]
        b = ordered_stops[idx + 1]
        total += _haversine_raw(a.lat, a.lng, b.lat, b.lng)
    total += _haversine_raw(ordered_stops[-1].lat, ordered_stops[-1].lng, depot_lat, depot_lng)
    return Decimal(str(total)).quantize(_DIST_QUANT, rounding=ROUND_HALF_UP)


def solve_nearest_neighbour_2opt(
    *,
    depot_lat: float,
    depot_lng: float,
    capacity_kg: Decimal,
    stops: list[RouteStopDemand],
) -> tuple[list[RouteStopDemand], Decimal]:
    """Deterministic capacitated Nearest-Neighbour + 2-opt route solver (FR-PICK-02 fallback)."""
    remaining = list(stops)
    selected: list[RouteStopDemand] = []
    cur_lat, cur_lng = depot_lat, depot_lng
    loaded = Decimal("0.000")

    while remaining:
        feasible = [s for s in remaining if loaded + s.demand_kg <= capacity_kg]
        if not feasible:
            break
        nxt = min(
            feasible,
            key=lambda s: (_haversine_raw(cur_lat, cur_lng, s.lat, s.lng), s.shop_code),
        )
        selected.append(nxt)
        remaining.remove(nxt)
        loaded += nxt.demand_kg
        cur_lat, cur_lng = nxt.lat, nxt.lng

    if len(selected) >= 3:
        selected = _two_opt(depot_lat, depot_lng, selected)

    return selected, route_distance_km(
        depot_lat=depot_lat,
        depot_lng=depot_lng,
        ordered_stops=selected,
    )


def _two_opt(
    depot_lat: float,
    depot_lng: float,
    route: list[RouteStopDemand],
) -> list[RouteStopDemand]:
    best = list(route)
    n = len(best)

    def _tour_cost(seq: list[RouteStopDemand]) -> float:
        cost = _haversine_raw(depot_lat, depot_lng, seq[0].lat, seq[0].lng)
        for i in range(len(seq) - 1):
            cost += _haversine_raw(seq[i].lat, seq[i].lng, seq[i + 1].lat, seq[i + 1].lng)
        cost += _haversine_raw(seq[-1].lat, seq[-1].lng, depot_lat, depot_lng)
        return cost

    best_cost = _tour_cost(best)
    improved = True
    while improved:
        improved = False
        for i in range(n - 1):
            for j in range(i + 1, n):
                candidate = best[:i] + list(reversed(best[i : j + 1])) + best[j + 1 :]
                cand_cost = _tour_cost(candidate)
                if cand_cost + 1e-6 < best_cost:
                    best = candidate
                    best_cost = cand_cost
                    improved = True
    return best
