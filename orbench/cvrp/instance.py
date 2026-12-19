"""CVRP instance representation and CVRPLIB parser.

Supported edge weights: EUC_2D (rounded euclidean, TSPLIB nint) and
EXPLICIT FULL_MATRIX. Tested on the A / E / X instance sets of CVRPLIB.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


def _nint(x: float) -> int:
    return int(x + 0.5)


@dataclass
class CVRPInstance:
    name: str
    capacity: int
    demands: List[int]                 # index 0 = depot
    coords: List[tuple] | None         # index 0 = depot, None for EXPLICIT
    dist: List[List[int]]              # (n+1) x (n+1) integer matrix
    num_vehicles: int
    bks: int | None = None             # best known solution cost
    demand_sum: int = field(init=False)
    n_customers: int = field(init=False)

    def __post_init__(self):
        self.n_customers = len(self.demands) - 1
        self.demand_sum = sum(self.demands[1:])

    # ---- evaluation helpers -------------------------------------------------
    def route_cost(self, route: List[int]) -> int:
        """Cost of a closed route depot -> route[0] -> ... -> depot."""
        if not route:
            return 0
        d, total, prev = self.dist, 0, 0
        for c in route:
            total += d[prev][c]
            prev = c
        return total + d[prev][0]

    def cost(self, routes: List[List[int]]) -> int:
        return sum(self.route_cost(r) for r in routes)

    def route_load(self, route: List[int]) -> int:
        return sum(self.demands[c] for c in route)

    def is_feasible(self, routes: List[List[int]]) -> bool:
        """Every customer served exactly once, each route within capacity."""
        seen = []
        for r in routes:
            if self.route_load(r) > self.capacity:
                return False
            seen.extend(r)
        return sorted(seen) == list(range(1, self.n_customers + 1))

    def gap_pct(self, cost: float) -> float | None:
        if not self.bks:
            return None
        return 100.0 * (cost - self.bks) / self.bks


_SECTIONS = ("NODE_COORD_SECTION", "DEMAND_SECTION", "DEPOT_SECTION",
             "EDGE_WEIGHT_SECTION", "SERVICE_TIME_SECTION", "DEPOT_SECTION")


def read_vrp(path: str | Path, bks: int | None = None) -> CVRPInstance:
    path = Path(path)
    fields: dict[str, str] = {}
    sections: dict[str, list[str]] = {}
    cur = None

    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line == "EOF":
            break
        if line.endswith("_SECTION"):
            cur = line
            sections[cur] = []
            continue
        if ":" in line and cur is None:
            k, v = line.split(":", 1)
            fields[k.strip().upper()] = v.strip()
            continue
        if cur:
            sections[cur].append(line)

    name = fields.get("NAME", path.stem)
    dim = int(fields["DIMENSION"])
    capacity = int(float(fields["CAPACITY"]))
    ewt = fields.get("EDGE_WEIGHT_TYPE", "EUC_2D").upper()

    coords = None
    if "NODE_COORD_SECTION" in sections:
        coords = [None] * dim
        for row in sections["NODE_COORD_SECTION"]:
            p = row.split()
            idx = int(p[0]) - 1
            coords[idx] = (float(p[1]), float(p[2]))

    demands = [0] * dim
    if "DEMAND_SECTION" in sections:
        for row in sections["DEMAND_SECTION"]:
            p = row.split()
            demands[int(p[0]) - 1] = int(float(p[1]))

    depot = 0
    if "DEPOT_SECTION" in sections:
        depot = int(sections["DEPOT_SECTION"][0].split()[0]) - 1
    if depot != 0:
        raise ValueError("this parser expects the depot to be node 1")

    # distance matrix (always integer, as required by the benchmark)
    dist = [[0] * dim for _ in range(dim)]
    if ewt.startswith("EUC"):
        for i in range(dim):
            xi, yi = coords[i]
            for j in range(i + 1, dim):
                xj, yj = coords[j]
                v = _nint(math.hypot(xi - xj, yi - yj))
                dist[i][j] = dist[j][i] = v
    elif ewt == "EXPLICIT":
        flat: list[int] = []
        for row in sections["EDGE_WEIGHT_SECTION"]:
            flat.extend(int(float(x)) for x in row.split())
        if len(flat) != dim * dim:
            raise ValueError(f"expected {dim*dim} weights, got {len(flat)}")
        for i in range(dim):
            dist[i] = flat[i * dim:(i + 1) * dim]
    else:
        raise ValueError(f"unsupported EDGE_WEIGHT_TYPE: {ewt}")

    # number of vehicles: prefer COMMENT "No of trucks: K", else the -kN suffix
    k = None
    comment = fields.get("COMMENT", "")
    m = re.search(r"No of\s+trucks:\s*(\d+)", comment)
    if m:
        k = int(m.group(1))
    if k is None:
        m = re.search(r"-k(\d+)$", name)
        k = int(m.group(1)) if m else 0
    if k == 0:
        k = math.ceil(sum(demands) / capacity)

    if bks is None:
        sol = path.with_suffix(".sol")
        if sol.exists():
            m = re.search(r"Cost\s+(\d+)", sol.read_text(encoding="utf-8", errors="ignore"))
            if m:
                bks = int(m.group(1))

    return CVRPInstance(name=name, capacity=capacity, demands=demands, coords=coords,
                        dist=dist, num_vehicles=k, bks=bks)


def read_solution(path: str | Path) -> list[list[int]]:
    """Read a CVRPLIB .sol file (1-based routes) into 0-based node lists."""
    routes = []
    for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.lower().startswith("route"):
            routes.append([int(x) for x in line.split(":", 1)[1].split()])
    return routes
