"""Iterated Local Search (ILS) for CVRP.

Why ILS and not DE?  We first implemented a random-key DE (see
docs/ablation_de.md).  On 30-100 customer instances its gap stayed at 40-110%:
the giant-tour split is too rugged a landscape for differential moves and the
whole budget is spent drifting.  A simple ILS with three classic neighbourhood
moves converges to a few percent of the best-known solution in a couple of
seconds, so this is what the benchmark uses as the "self-implemented
metaheuristic".

Structure
---------
local_search(routes):  repeat until no improving move is found
    * 2-opt   inside a single route
    * relocate one customer to its cheapest feasible position in another route
    * swap      two customers that live in different routes
perturb(routes):  ruin & recreate - drop k random customers and re-insert each
                  one at its cheapest feasible position
ils_cvrp():       perturb -> local_search -> keep if better than current best
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import List, Tuple

from .heuristics import _two_opt_route
from .instance import CVRPInstance


@dataclass
class ILSResult:
    routes: List[List[int]]
    cost: int
    iterations: int
    history: List[Tuple[float, int]]   # (elapsed_s, best_cost) after each outer iteration


def local_search(inst: CVRPInstance, routes: List[List[int]]) -> List[List[int]]:
    d, dem, cap = inst.dist, inst.demands, inst.capacity
    routes = [list(r) for r in routes if r]

    while True:
        # (1) 2-opt inside each route
        improved = False
        for k, r in enumerate(routes):
            new_r = _two_opt_route(inst, r)
            if inst.route_cost(new_r) < inst.route_cost(r):
                routes[k] = new_r
                improved = True
        if improved:
            continue

        # (2) best relocate move
        loads = [inst.route_load(r) for r in routes]
        best_delta, best_move = 0, None
        for ai, a in enumerate(routes):
            la = len(a)
            for i in range(la):
                c = a[i]
                prev = a[i - 1] if i > 0 else 0
                nxt = a[i + 1] if i + 1 < la else 0
                gain = d[prev][c] + d[c][nxt] - d[prev][nxt]
                for bi, b in enumerate(routes):
                    if bi == ai or loads[bi] + dem[c] > cap:
                        continue
                    for p in range(len(b) + 1):
                        x = b[p - 1] if p > 0 else 0
                        y = b[p] if p < len(b) else 0
                        delta = (d[x][c] + d[c][y] - d[x][y]) - gain
                        if delta < best_delta:
                            best_delta, best_move = delta, (ai, i, bi, p)
        if best_move is not None:
            ai, i, bi, p = best_move
            c = routes[ai].pop(i)
            routes[bi].insert(p, c)
            continue

        # (3) best swap between two different routes
        best_delta, best_move = 0, None
        for ai in range(len(routes)):
            a = routes[ai]
            for bi in range(ai + 1, len(routes)):
                b = routes[bi]
                for i, c1 in enumerate(a):
                    p1 = a[i - 1] if i > 0 else 0
                    n1 = a[i + 1] if i + 1 < len(a) else 0
                    for j, c2 in enumerate(b):
                        if loads[ai] - dem[c1] + dem[c2] > cap:
                            continue
                        if loads[bi] - dem[c2] + dem[c1] > cap:
                            continue
                        p2 = b[j - 1] if j > 0 else 0
                        n2 = b[j + 1] if j + 1 < len(b) else 0
                        delta = (d[p1][c2] + d[c2][n1] - d[p1][c1] - d[c1][n1]
                                 + d[p2][c1] + d[c1][n2] - d[p2][c2] - d[c2][n2])
                        if delta < best_delta:
                            best_delta, best_move = delta, (ai, i, bi, j)
        if best_move is not None:
            ai, i, bi, j = best_move
            routes[ai][i], routes[bi][j] = routes[bi][j], routes[ai][i]
            continue

        break

    return routes


def perturb(inst: CVRPInstance, routes: List[List[int]], rng: random.Random,
            k: int) -> List[List[int]]:
    """Ruin & recreate: remove k random customers, reinsert at cheapest position."""
    d, dem, cap = inst.dist, inst.demands, inst.capacity
    routes = [list(r) for r in routes if r]
    flat = [(ri, c) for ri, r in enumerate(routes) for c in r]
    if not flat:
        return routes
    k = min(k, len(flat))
    removed = [c for _, c in rng.sample(flat, k)]
    rem_set = set(removed)
    routes = [[c for c in r if c not in rem_set] for r in routes]
    routes = [r for r in routes if r]

    rng.shuffle(removed)
    for c in removed:
        best_delta, best_pos = None, None
        for bi, b in enumerate(routes):
            if inst.route_load(b) + dem[c] > cap:
                continue
            for p in range(len(b) + 1):
                x = b[p - 1] if p > 0 else 0
                y = b[p] if p < len(b) else 0
                delta = d[x][c] + d[c][y] - d[x][y]
                if best_delta is None or delta < best_delta:
                    best_delta, best_pos = delta, (bi, p)
        if best_pos is None:
            routes.append([c])
        else:
            routes[best_pos[0]].insert(best_pos[1], c)
    return routes


def ils_cvrp(inst: CVRPInstance, time_limit_s: float = 3.0, seed: int = 0,
             start_routes: List[List[int]] | None = None,
             k_min: int | None = None, k_max: int | None = None) -> ILSResult:
    rng = random.Random(seed)
    n = inst.n_customers
    k_min = k_min or max(2, n // 20)
    k_max = k_max or max(4, n // 6)

    if start_routes is None:
        from .heuristics import clarke_wright
        cur = local_search(inst, clarke_wright(inst, two_opt=False))
    else:
        cur = local_search(inst, start_routes)
    best = [r[:] for r in cur]
    best_cost = inst.cost(best)

    t0 = time.perf_counter()
    history: List[Tuple[float, int]] = [(0.0, best_cost)]
    it = 0
    while time.perf_counter() - t0 < time_limit_s:
        it += 1
        cand = perturb(inst, cur, rng, rng.randint(k_min, k_max))
        cand = local_search(inst, cand)
        c_cost = inst.cost(cand)
        # acceptance: always move to a candidate that is not much worse,
        # otherwise restart from the best solution found so far
        if c_cost <= inst.cost(cur):
            cur = cand
        if c_cost < best_cost:
            best, best_cost = [r[:] for r in cand], c_cost
            history.append((time.perf_counter() - t0, best_cost))
        if it % 25 == 0 and c_cost > best_cost * 1.05:
            cur = [r[:] for r in best]

    return ILSResult(routes=best, cost=best_cost, iterations=it, history=history)
