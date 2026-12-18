"""Capacitated pickup route solver: OR-Tools CVRP with Nearest-Neighbour + 2-opt fallback."""

from __future__ import annotations

import importlib
import time
from decimal import Decimal
from typing import Any

from phero.application.ports.logistics import RoutePlanSolution
from phero.domain.services.pickup_routing import (
    RouteStopDemand,
    haversine_km,
    route_distance_km,
    solve_nearest_neighbour_2opt,
)


def _solve_with_ortools(
    *,
    depot_lat: float,
    depot_lng: float,
    capacity_kg: Decimal,
    stops: list[RouteStopDemand],
    time_limit_s: int,
) -> tuple[list[RouteStopDemand], Decimal] | None:
    """Attempt CVRP solve with OR-Tools if installed; return None to trigger fallback."""
    try:
        pywrapcp: Any = importlib.import_module("ortools.constraint_solver.pywrapcp")
        enums: Any = importlib.import_module("ortools.constraint_solver.routing_enums_pb2")
    except ImportError:
        return None

    coords = [(depot_lat, depot_lng)] + [(s.lat, s.lng) for s in stops]
    n = len(coords)
    dist_matrix = [
        [
            int(haversine_km(coords[i][0], coords[i][1], coords[j][0], coords[j][1]) * 100)
            for j in range(n)
        ]
        for i in range(n)
    ]
    demands = [0] + [max(1, int(s.demand_kg * 1000)) for s in stops]
    cap_g = max(1, int(capacity_kg * 1000))

    manager = pywrapcp.RoutingIndexManager(n, 1, 0)
    routing = pywrapcp.RoutingModel(manager)

    def _dist_cb(from_index: int, to_index: int) -> int:
        from_node = int(manager.IndexToNode(from_index))
        to_node = int(manager.IndexToNode(to_index))
        return dist_matrix[from_node][to_node]

    transit_idx = routing.RegisterTransitCallback(_dist_cb)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_idx)

    def _demand_cb(from_index: int) -> int:
        return demands[int(manager.IndexToNode(from_index))]

    demand_idx = routing.RegisterUnaryTransitCallback(_demand_cb)
    routing.AddDimensionWithVehicleCapacity(demand_idx, 0, [cap_g], True, "Capacity")

    # Allow dropping stops if total demand exceeds single-van capacity (high drop penalty).
    for node in range(1, n):
        routing.AddDisjunction([manager.NodeToIndex(node)], 1_000_000)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = enums.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.time_limit.seconds = max(1, time_limit_s)

    solution = routing.SolveWithParameters(params)
    if solution is None:
        return None

    ordered: list[RouteStopDemand] = []
    index = routing.Start(0)
    while not routing.IsEnd(index):
        node = manager.IndexToNode(index)
        if node > 0:
            ordered.append(stops[node - 1])
        index = solution.Value(routing.NextVar(index))

    return ordered, route_distance_km(
        depot_lat=depot_lat,
        depot_lng=depot_lng,
        ordered_stops=ordered,
    )


class CapacitatedRouteSolver:
    """Solves capacitated van routing within <= 2 s via OR-Tools or Nearest-Neighbour + 2-opt."""

    def __init__(self, *, time_limit_s: int = 1, force_fallback: bool = False) -> None:
        self._time_limit_s = time_limit_s
        self._force_fallback = force_fallback

    def solve(
        self,
        *,
        depot_lat: float,
        depot_lng: float,
        capacity_kg: Decimal,
        stops: list[RouteStopDemand],
    ) -> RoutePlanSolution:
        started = time.perf_counter()
        if not self._force_fallback and stops:
            ortools_res = _solve_with_ortools(
                depot_lat=depot_lat,
                depot_lng=depot_lng,
                capacity_kg=capacity_kg,
                stops=stops,
                time_limit_s=self._time_limit_s,
            )
            if ortools_res is not None:
                ordered, distance = ortools_res
                elapsed_ms = max(1, round((time.perf_counter() - started) * 1000))
                return RoutePlanSolution(
                    ordered_stops=ordered,
                    distance_km=distance,
                    solver="ortools_cvrp",
                    solve_ms=elapsed_ms,
                )

        ordered, distance = solve_nearest_neighbour_2opt(
            depot_lat=depot_lat,
            depot_lng=depot_lng,
            capacity_kg=capacity_kg,
            stops=stops,
        )
        elapsed_ms = max(1, round((time.perf_counter() - started) * 1000))
        return RoutePlanSolution(
            ordered_stops=ordered,
            distance_km=distance,
            solver="nearest_neighbour_2opt",
            solve_ms=elapsed_ms,
        )
