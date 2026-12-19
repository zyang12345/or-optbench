"""Benchmark runner for the CVRP family: runs every method on every instance,
aggregates seeds and writes CSV/JSON artefacts under results/."""
from __future__ import annotations

import csv
import json
import statistics
import time
from pathlib import Path
from typing import Iterable

from .heuristics import clarke_wright, nearest_neighbor
from .ils import ils_cvrp
from .instance import read_vrp
from .ortools_solver import solve_ortools

METHODS = ["NN", "CW+2opt", "ILS", "OR-Tools"]


def _run_instance(path: Path, seeds: int, time_limit_s: float, conv_rows: list):
    inst = read_vrp(path)
    rows, solutions = [], {}

    def record(method: str, costs: list[int], times: list[float], vehicles: list[int]):
        mean = statistics.mean(costs)
        std = statistics.stdev(costs) if len(costs) > 1 else 0.0
        rows.append({
            "instance": inst.name, "n": inst.n_customers, "k": inst.num_vehicles,
            "bks": inst.bks, "method": method, "runs": len(costs),
            "vehicles_mean": round(statistics.mean(vehicles), 2),
            "cost_mean": round(mean, 2), "cost_std": round(std, 2),
            "cost_best": min(costs),
            "gap_mean_pct": round(inst.gap_pct(mean), 2),
            "gap_best_pct": round(inst.gap_pct(min(costs)), 2),
            "time_mean_s": round(statistics.mean(times), 4),
        })

    # 1) nearest neighbour (deterministic)
    t0 = time.perf_counter()
    r = nearest_neighbor(inst)
    record("NN", [inst.cost(r)], [time.perf_counter() - t0], [len(r)])
    solutions["NN"] = r

    # 2) Clarke-Wright savings + 2-opt (deterministic)
    t0 = time.perf_counter()
    r = clarke_wright(inst, two_opt=True)
    record("CW+2opt", [inst.cost(r)], [time.perf_counter() - t0], [len(r)])
    solutions["CW+2opt"] = r

    # 3) our ILS metaheuristic, same time budget as OR-Tools, repeated over seeds
    costs, times, vehicles, best = [], [], [], None
    for s in range(seeds):
        t0 = time.perf_counter()
        res = ils_cvrp(inst, time_limit_s=time_limit_s, seed=s)
        elapsed = time.perf_counter() - t0
        costs.append(res.cost)
        times.append(elapsed)
        vehicles.append(len(res.routes))
        if best is None or res.cost < best.cost:
            best = res
        for t, val in res.history:
            conv_rows.append({"instance": inst.name, "seed": s,
                              "time_s": round(t, 4), "best_cost": val})
    record("ILS", costs, times, vehicles)
    solutions["ILS"] = best.routes

    # 4) OR-Tools routing model with guided local search
    routes, cost, elapsed = solve_ortools(inst, time_limit_s=time_limit_s)
    if routes is not None:
        record("OR-Tools", [cost], [elapsed], [len(routes)])
        solutions["OR-Tools"] = routes

    return rows, inst.name, solutions


def benchmark_cvrp(instance_paths: Iterable[Path], seeds: int = 5,
                   time_limit_s: float = 3.0, results_dir: str | Path = "results"
                   ) -> list[dict]:
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    conv_rows: list[dict] = []
    solutions: dict[str, dict] = {}
    for path in instance_paths:
        part_rows, name, sol = _run_instance(Path(path), seeds, time_limit_s, conv_rows)
        rows.extend(part_rows)
        solutions[name] = sol

    fields = ["instance", "n", "k", "bks", "method", "runs", "vehicles_mean", "cost_mean",
              "cost_std", "cost_best", "gap_mean_pct", "gap_best_pct", "time_mean_s"]
    with open(results_dir / "cvrp_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    with open(results_dir / "cvrp_convergence.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["instance", "seed", "time_s", "best_cost"])
        w.writeheader()
        w.writerows(conv_rows)

    with open(results_dir / "cvrp_solutions.json", "w", encoding="utf-8") as f:
        json.dump(solutions, f)

    return rows
