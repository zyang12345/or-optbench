"""Constructive baselines for CVRP: nearest neighbour and Clarke-Wright savings."""
from __future__ import annotations

from typing import List

from .instance import CVRPInstance


def nearest_neighbor(inst: CVRPInstance) -> List[List[int]]:
    """Capacity-aware nearest neighbour: open a new route whenever the next
    cheapest customer does not fit any more."""
    d, dem, cap = inst.dist, inst.demands, inst.capacity
    unvisited = set(range(1, inst.n_customers + 1))
    routes: List[List[int]] = []
    while unvisited:
        route, load, cur = [], 0, 0
        while True:
            candidates = [c for c in unvisited if load + dem[c] <= cap]
            if not candidates:
                break
            nxt = min(candidates, key=lambda c: (d[cur][c], c))
            route.append(nxt)
            unvisited.discard(nxt)
            load += dem[nxt]
            cur = nxt
        routes.append(route)
    return routes


def _two_opt_route(inst: CVRPInstance, route: List[int]) -> List[int]:
    """First-improvement 2-opt on a single route (depot at both ends)."""
    if len(route) < 3:
        return route
    d = inst.dist
    seq = [0] + route + [0]
    improved = True
    while improved:
        improved = False
        m = len(seq)
        for i in range(1, m - 2):
            for j in range(i + 1, m - 1):
                a, b, c, e = seq[i - 1], seq[i], seq[j], seq[j + 1]
                if d[a][b] + d[c][e] > d[a][c] + d[b][e]:
                    seq[i:j + 1] = seq[i:j + 1][::-1]
                    improved = True
    return [x for x in seq if x != 0]


def clarke_wright(inst: CVRPInstance, two_opt: bool = True) -> List[List[int]]:
    """Parallel Clarke-Wright savings, optionally polished with 2-opt."""
    d, dem, cap = inst.dist, inst.demands, inst.capacity
    customers = list(range(1, inst.n_customers + 1))

    routes = {c: [c] for c in customers}
    demand = {c: dem[c] for c in customers}
    where = {c: c for c in customers}          # customer -> route id

    savings = []
    for i in customers:
        for j in range(i + 1, inst.n_customers + 1):
            savings.append((d[0][i] + d[0][j] - d[i][j], i, j))
    savings.sort(reverse=True)

    for s, i, j in savings:
        if s <= 0:
            break
        ri, rj = where[i], where[j]
        if ri == rj:
            continue
        # i must be an endpoint of route ri, j must be an endpoint of route rj
        if routes[ri][-1] == i:
            pass
        elif routes[ri][0] == i:
            routes[ri].reverse()
        else:
            continue
        if routes[rj][0] == j:
            pass
        elif routes[rj][-1] == j:
            routes[rj].reverse()
        else:
            continue
        if demand[ri] + demand[rj] > cap:
            continue
        routes[ri] = routes[ri] + routes[rj]
        demand[ri] += demand[rj]
        for c in routes[rj]:
            where[c] = ri
        del routes[rj]

    out = list(routes.values())
    if two_opt:
        out = [_two_opt_route(inst, r) for r in out]
    return out
