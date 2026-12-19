"""Priority dispatching rules on top of the Giffler-Thompson active schedule generator.

Rules implemented: SPT (shortest processing time), MWKR (most work remaining),
FIFO (earliest start time, job-order tie break). Classical baselines: instant
to compute, but typically far from optimal - a useful contrast to CP-SAT.
"""
from __future__ import annotations

from typing import List, Tuple

from .instance import JSSPInstance

Schedule = List[Tuple[int, int, int, int]]   # (start, end, job, machine)


def giffler_thompson(inst: JSSPInstance, rule: str = "SPT") -> Tuple[int, List[Schedule]]:
    n, m, ops = inst.n_jobs, inst.n_machines, inst.ops
    next_op = [0] * n
    job_ready = [0] * n
    machine_ready = [0] * m
    remaining = [sum(d for _, d in job) for job in ops]
    machine_log: List[Schedule] = [[] for _ in range(m)]
    done = 0

    while done < n:
        cands = []                              # (job, mach, dur, est)
        for j in range(n):
            if next_op[j] < m:
                mach, dur = ops[j][next_op[j]]
                est = max(job_ready[j], machine_ready[mach])
                cands.append((j, mach, dur, est))

        # operation that finishes first sets the conflict window
        j_star, m_star, d_star, e_star = min(cands, key=lambda x: (x[3] + x[2], x[0]))
        limit = e_star + d_star
        conflict = [c for c in cands if c[1] == m_star and c[3] < limit]

        if rule == "SPT":
            chosen = min(conflict, key=lambda x: (x[2], x[0]))
        elif rule == "MWKR":
            chosen = min(conflict, key=lambda x: (-remaining[x[0]], x[0]))
        elif rule == "FIFO":
            chosen = min(conflict, key=lambda x: (x[3], x[0]))
        else:
            raise ValueError(f"unknown rule: {rule}")

        j, mach, dur, _ = chosen
        start = max(job_ready[j], machine_ready[mach])
        end = start + dur
        machine_log[mach].append((start, end, j, mach))
        job_ready[j] = end
        machine_ready[mach] = end
        remaining[j] -= dur
        next_op[j] += 1
        if next_op[j] == m:
            done += 1

    return max(job_ready), machine_log
