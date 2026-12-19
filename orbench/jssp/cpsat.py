"""JSSP solved with CP-SAT (OR-Tools constraint programming).

Model: one interval variable per operation, a chain constraint per job
(operation k+1 starts after operation k ends) and a NoOverlap constraint per
machine. Objective: minimise the makespan.
"""
from __future__ import annotations

import time
from typing import List, Tuple

from .instance import JSSPInstance


def solve_cpsat(inst: JSSPInstance, time_limit_s: float = 10.0, workers: int = 8,
                seed: int = 0, log: bool = False):
    """Returns (makespan, schedule[(start, end, job, machine)], wall_seconds, status)."""
    from ortools.sat.python import cp_model

    model = cp_model.CpModel()
    horizon = inst.total_work
    machine_intervals = [[] for _ in range(inst.n_machines)]
    job_end = []
    starts = {}

    for j, job in enumerate(inst.ops):
        prev_end = None
        for k, (mach, dur) in enumerate(job):
            s = model.NewIntVar(0, horizon, f"s_{j}_{k}")
            e = model.NewIntVar(0, horizon, f"e_{j}_{k}")
            model.Add(e == s + dur)
            iv = model.NewIntervalVar(s, dur, e, f"iv_{j}_{k}")
            machine_intervals[mach].append(iv)
            if prev_end is not None:
                model.Add(s >= prev_end)
            prev_end = e
            starts[(j, k)] = s
        job_end.append(prev_end)

    for intervals in machine_intervals:
        model.AddNoOverlap(intervals)

    makespan = model.NewIntVar(0, horizon, "makespan")
    model.AddMaxEquality(makespan, job_end)
    model.Minimize(makespan)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    solver.parameters.num_search_workers = workers
    solver.parameters.random_seed = seed
    solver.parameters.log_search_progress = log

    t0 = time.perf_counter()
    status = solver.Solve(model)
    elapsed = time.perf_counter() - t0

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None, None, elapsed, solver.StatusName(status)

    schedule = []
    for j, job in enumerate(inst.ops):
        for k, (mach, dur) in enumerate(job):
            s = solver.Value(starts[(j, k)])
            schedule.append((s, s + dur, j, mach))
    return int(solver.ObjectiveValue()), schedule, elapsed, solver.StatusName(status)
