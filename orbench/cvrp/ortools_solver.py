"""OR-Tools RoutingModel wrapper (engineering-style solver for CVRP)."""
from __future__ import annotations

import time
from typing import List, Tuple

from .instance import CVRPInstance

FIRST_SOLUTION = {
    "PATH_CHEAPEST_ARC": "PATH_CHEAPEST_ARC",
    "AUTOMATIC": "AUTOMATIC",
    "SAVINGS": "SAVINGS",
}


def solve_ortools(inst: CVRPInstance, time_limit_s: float = 3.0,
                  first_solution: str = "PATH_CHEAPEST_ARC",
                  metaheuristic: str = "GUIDED_LOCAL_SEARCH",
                  extra_vehicles: int = 5
                  ) -> Tuple[List[List[int]] | None, int | None, float]:
    """Solve with OR-Tools routing model. Returns (routes, cost, wall_seconds).

    The benchmark does not cap the fleet: every method may use as many vehicles
    as it likes and is compared on total distance only.  OR-Tools still needs a
    hard upper bound in the model, so we give it K + extra_vehicles vehicles
    (K = the fleet size reported in the CVRPLIB instance).  On tight instances
    (X-n101-k25 has only 3 units of spare capacity in total) this makes the
    difference between "no solution found" and a feasible schedule.
    """
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2

    t0 = time.perf_counter()
    n = inst.n_customers + 1
    num_vehicles = min(inst.n_customers, inst.num_vehicles + extra_vehicles)
    manager = pywrapcp.RoutingIndexManager(n, num_vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    def distance_cb(from_index: int, to_index: int) -> int:
        i = manager.IndexToNode(from_index)
        j = manager.IndexToNode(to_index)
        return inst.dist[i][j]

    transit = routing.RegisterTransitCallback(distance_cb)
    routing.SetArcCostEvaluatorOfAllVehicles(transit)

    def demand_cb(from_index: int) -> int:
        return inst.demands[manager.IndexToNode(from_index)]

    demand_idx = routing.RegisterUnaryTransitCallback(demand_cb)
    routing.AddDimensionWithVehicleCapacity(
        demand_idx, 0, [inst.capacity] * num_vehicles, True, "Capacity")

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = getattr(
        routing_enums_pb2.FirstSolutionStrategy, FIRST_SOLUTION[first_solution])
    params.local_search_metaheuristic = getattr(
        routing_enums_pb2.LocalSearchMetaheuristic, metaheuristic)
    params.time_limit.FromMilliseconds(int(time_limit_s * 1000))

    solution = routing.SolveWithParameters(params)
    elapsed = time.perf_counter() - t0
    if solution is None:
        return None, None, elapsed

    routes: List[List[int]] = []
    for v in range(num_vehicles):
        route, index = [], routing.Start(v)
        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            if node != 0:
                route.append(node)
            index = solution.Value(routing.NextVar(index))
        if route:
            routes.append(route)
    return routes, inst.cost(routes), elapsed
