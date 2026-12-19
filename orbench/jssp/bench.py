"""Benchmark runner for the JSSP family: dispatching rules vs CP-SAT."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .cpsat import solve_cpsat
from .dispatching import giffler_thompson
from .instance import read_taillard

BKS_FALLBACK = {"ta01": 1231, "ta02": 1244, "ta21": 1642, "ta31": 1764, "ta41": 2005}


def benchmark_jssp(instance_paths, time_limit_s: float = 10.0,
                   results_dir: str | Path = "results") -> list[dict]:
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    bks_file = Path("data/jssp/bks.json")
    bks_table = {}
    if bks_file.exists():
        data = json.loads(bks_file.read_text(encoding="utf-8"))
        for name, item in data.items():
            bks_table[name] = item.get("optimum")

    rows, schedules = [], {}
    for path in instance_paths:
        path = Path(path)
        name = path.stem
        bks = bks_table.get(name) or BKS_FALLBACK.get(name)
        inst = read_taillard(path, bks=bks)
        base = {"instance": name, "jobs": inst.n_jobs, "machines": inst.n_machines, "bks": bks}

        for rule in ("SPT", "MWKR", "FIFO"):
            import time
            t0 = time.perf_counter()
            ms, log = giffler_thompson(inst, rule=rule)
            dt = time.perf_counter() - t0
            rows.append({**base, "method": rule, "makespan": ms,
                         "gap_pct": round(inst.gap_pct(ms), 2), "time_s": round(dt, 5)})

        ms, sched, dt, status = solve_cpsat(inst, time_limit_s=time_limit_s)
        if ms is not None:
            rows.append({**base, "method": "CP-SAT", "makespan": ms,
                         "gap_pct": round(inst.gap_pct(ms), 2), "time_s": round(dt, 4)})
            schedules[name] = (ms, sched)

    fields = ["instance", "jobs", "machines", "bks", "method", "makespan", "gap_pct", "time_s"]
    with open(results_dir / "jssp_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    # persist the best schedule for the Gantt chart
    with open(results_dir / "jssp_schedule.json", "w", encoding="utf-8") as f:
        json.dump(schedules, f)
    return rows
