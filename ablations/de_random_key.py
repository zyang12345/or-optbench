"""Differential Evolution for CVRP via random-key encoding + optimal split.

Design notes (this is the part interviewers ask about):
  * DE is a continuous optimiser, CVRP is a permutation problem.  Instead of
    repairing a permutation after crossover, we search keys in [0, 1]^n and
    let a decoder map a key vector to a feasible solution.
  * Decoding is Prins' "giant tour + split" idea:
      1. argsort(keys) -> giant tour (an ordering of all customers);
      2. split the tour into capacity-feasible routes with an exact DP that
         minimises total distance (O(n * L), L = customers per route on average).
    The number of vehicles is not capped: with metric distances, merging two
    routes is never worse, so the distance-optimal split uses as few vehicles
    as capacity allows - in practice the same count as the CVRPLIB benchmark.
  * Boundary handling: reflection back into [0, 1]; binomial crossover with at
    least one gene taken from the mutant; DE/rand/1/bin.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dataclasses import dataclass
from typing import List, Tuple

import numpy as np

from orbench.cvrp.instance import CVRPInstance, read_vrp

INF = float("inf")


def _split(order: List[int], inst: CVRPInstance) -> Tuple[List[List[int]], int]:
    """Exact split of a giant tour into capacity-feasible routes (min distance).

    Returns (routes, total_distance).
    """
    n = len(order)
    cap, dem, d = inst.capacity, inst.demands, inst.dist
    dp = [INF] * (n + 1)
    parent = [-1] * (n + 1)
    dp[0] = 0

    for i in range(1, n + 1):
        # walk backwards from position i-1 and extend the last route
        load, cost, nxt = 0, 0, 0
        best, bj = INF, -1
        for j in range(i - 1, -1, -1):
            c = order[j]
            load += dem[c]
            if load > cap:
                break
            if j == i - 1:
                cost = d[0][c] + d[c][0]
            else:
                cost = cost - d[0][nxt] + d[0][c] + d[c][nxt]
            nxt = c
            v = dp[j] + cost
            if v < best:
                best, bj = v, j
        dp[i] = best
        parent[i] = bj

    routes: List[List[int]] = []
    i = n
    while i > 0:
        j = parent[i]
        routes.append(order[j:i])
        i = j
    routes.reverse()
    return routes, int(dp[n])


def decode(keys: np.ndarray, inst: CVRPInstance) -> Tuple[List[List[int]], int]:
    """Random-key vector -> (routes, total distance)."""
    order = (np.argsort(keys, kind="stable") + 1).tolist()
    return _split(order, inst)


@dataclass
class DEResult:
    routes: List[List[int]]
    cost: int
    history: List[float]      # best objective per generation


def de_cvrp(inst: CVRPInstance, seed: int = 0, pop_size: int = 60,
            generations: int = 300, F: float = 0.5, CR: float = 0.9) -> DEResult:
    rng = np.random.default_rng(seed)
    n = inst.n_customers

    pop = rng.random((pop_size, n))
    obj = np.empty(pop_size)

    best_obj = INF
    best_routes: List[List[int]] | None = None
    for i in range(pop_size):
        routes, cost = decode(pop[i], inst)
        obj[i] = cost
        if cost < best_obj:
            best_obj, best_routes = cost, routes

    history: List[float] = []

    # DE/rand/1/bin
    for _ in range(generations):
        for i in range(pop_size):
            idx = rng.choice(pop_size - 1, size=3, replace=False)
            idx = [j if j < i else j + 1 for j in idx]
            a, b, c = idx
            mutant = pop[a] + F * (pop[b] - pop[c])
            # bound handling: reflect back into [0, 1]
            mutant = np.where(mutant < 0.0, -mutant, mutant)
            mutant = np.where(mutant > 1.0, 2.0 - mutant, mutant)
            mutant = np.clip(mutant, 0.0, 1.0)

            cross = rng.random(n) < CR
            cross[rng.integers(n)] = True           # force at least one gene
            trial = np.where(cross, mutant, pop[i])

            routes, cost = decode(trial, inst)
            if cost < obj[i]:
                pop[i], obj[i] = trial, cost
                if cost < best_obj:
                    best_obj, best_routes = cost, routes

        history.append(float(best_obj))

    return DEResult(routes=best_routes, cost=int(best_obj), history=history)


if __name__ == "__main__":
    for p in sorted(Path("data/cvrp").glob("*.vrp")):
        inst = read_vrp(p)
        res = de_cvrp(inst, seed=0, pop_size=60, generations=300)
        print(f"{inst.name:<12} cost={res.cost:<7} gap={inst.gap_pct(res.cost):5.1f}% "
              f"vehicles={len(res.routes)}")
