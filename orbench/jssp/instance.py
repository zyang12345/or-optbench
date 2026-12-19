"""JSSP instance representation and Taillard-format parser (JSPLIB layout)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple


@dataclass
class JSSPInstance:
    name: str
    n_jobs: int
    n_machines: int
    ops: List[List[Tuple[int, int]]]      # ops[job][k] = (machine, duration)
    bks: int | None = None
    total_work: int = field(init=False)

    def __post_init__(self):
        self.total_work = sum(d for job in self.ops for _, d in job)

    def gap_pct(self, makespan: float) -> float | None:
        if not self.bks:
            return None
        return 100.0 * (makespan - self.bks) / self.bks


def read_taillard(path: str | Path, bks: int | None = None) -> JSSPInstance:
    """JSPLIB files: first line 'n m', then n lines of m (machine, duration) pairs."""
    path = Path(path)
    tokens = path.read_text(encoding="utf-8", errors="ignore").split()
    it = iter(tokens)
    n, m = int(next(it)), int(next(it))
    ops = []
    for _ in range(n):
        job = []
        for _ in range(m):
            mach, dur = int(next(it)), int(next(it))
            job.append((mach, dur))
        ops.append(job)
    return JSSPInstance(name=path.stem, n_jobs=n, n_machines=m, ops=ops, bks=bks)
