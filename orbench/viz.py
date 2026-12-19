"""Figures for the README: routes, gap bars, DE convergence, time-quality trade-off, Gantt."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PALETTE = {"NN": "#9e9e9e", "CW+2opt": "#2a9d8f", "ILS": "#e76f51", "OR-Tools": "#264653",
           "SPT": "#9e9e9e", "MWKR": "#2a9d8f", "FIFO": "#e9c46a", "CP-SAT": "#264653"}


def plot_cvrp_routes(vrp_path: Path, solutions: dict, out_png: Path, instance_name: str):
    from orbench.cvrp.instance import read_vrp
    inst = read_vrp(vrp_path)
    methods = [m for m in ("NN", "CW+2opt", "ILS", "OR-Tools") if m in solutions]
    fig, axes = plt.subplots(1, len(methods), figsize=(4.2 * len(methods), 4.2), squeeze=False)
    for ax, m in zip(axes[0], methods):
        routes = solutions[m]
        # stable colour per route id
        for i, route in enumerate(routes):
            xs = [0] + route + [0]
            ax.plot([inst.coords[n][0] for n in xs], [inst.coords[n][1] for n in xs],
                    linewidth=1.3, color=plt.cm.tab20(i % 20), alpha=0.9)
        ax.scatter([c[0] for c in inst.coords[1:]], [c[1] for c in inst.coords[1:]],
                   s=14, color="#333333", zorder=3)
        ax.scatter([inst.coords[0][0]], [inst.coords[0][1]], s=70, marker="*",
                   color="#d62828", zorder=4)
        cost = inst.cost(routes)
        gap = 100.0 * (cost - inst.bks) / inst.bks
        ax.set_title(f"{m}: {cost}  (gap {gap:.1f}%)", fontsize=11)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
    fig.suptitle(f"CVRP routes on {instance_name} (BKS {inst.bks})", fontsize=12)
    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    plt.close(fig)


def plot_cvrp_gap(results_csv: Path, out_png: Path):
    rows = list(csv.DictReader(open(results_csv, encoding="utf-8")))
    instances = []
    for r in rows:
        if r["instance"] not in instances:
            instances.append(r["instance"])
    methods = ["NN", "CW+2opt", "ILS", "OR-Tools"]
    data = {(r["instance"], r["method"]): float(r["gap_mean_pct"]) for r in rows}

    fig, ax = plt.subplots(figsize=(9, 4.2))
    width = 0.2
    xs = range(len(instances))
    for k, m in enumerate(methods):
        vals = [data.get((name, m), float("nan")) for name in instances]
        ax.bar([x + (k - 1.5) * width for x in xs], vals, width, label=m, color=PALETTE[m])
    ax.set_xticks(list(xs))
    ax.set_xticklabels(instances, rotation=15)
    ax.set_ylabel("gap to best known solution (%)")
    ax.axhline(0, color="#333333", linewidth=0.8)
    ax.set_title("Average gap to BKS by instance and method (lower is better)")
    ax.legend(frameon=False, ncol=4, loc="upper right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    plt.close(fig)


def plot_ils_convergence(conv_csv: Path, results_csv: Path, out_png: Path):
    """Gap to BKS over the 3-second time budget, one line per seed."""
    bks = {}
    for r in csv.DictReader(open(results_csv, encoding="utf-8")):
        bks[r["instance"]] = float(r["bks"])

    by_inst = defaultdict(lambda: defaultdict(list))
    for r in csv.DictReader(open(conv_csv, encoding="utf-8")):
        by_inst[r["instance"]][r["seed"]].append((float(r["time_s"]), float(r["best_cost"])))

    fig, ax = plt.subplots(figsize=(8.4, 4.4))
    for i, (name, seeds) in enumerate(by_inst.items()):
        for k, (seed, pts) in enumerate(sorted(seeds.items())):
            xs = [t for t, _ in pts]
            ys = [100.0 * (c - bks[name]) / bks[name] for _, c in pts]
            ax.plot(xs, ys, linewidth=1.1, alpha=0.45 if k else 0.9,
                    color=plt.cm.tab10(i), label=name if k == 0 else None)
    ax.set_xlabel("elapsed time (s)")
    ax.set_ylabel("gap to best known solution (%)")
    ax.set_title("ILS anytime behaviour within the 3 s budget (one line per seed)")
    ax.legend(frameon=False, ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    plt.close(fig)


def plot_tradeoff(results_csv: Path, out_png: Path):
    rows = list(csv.DictReader(open(results_csv, encoding="utf-8")))
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    for r in rows:
        m = r["method"]
        ax.scatter(float(r["time_mean_s"]), float(r["gap_mean_pct"]),
                   s=52, color=PALETTE[m], edgecolor="white", linewidth=0.6, zorder=3)
    for m in ("NN", "CW+2opt", "ILS", "OR-Tools"):
        sub = [r for r in rows if r["method"] == m]
        if not sub:
            continue
        ax.scatter([], [], color=PALETTE[m], label=m, s=52)
    ax.set_xscale("log")
    ax.set_xlabel("mean wall-clock time per instance (s, log scale)")
    ax.set_ylabel("mean gap to BKS (%)")
    ax.set_title("Time vs. solution quality on 5 CVRPLIB instances")
    ax.grid(alpha=0.25, linewidth=0.5)
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    plt.close(fig)


def plot_jssp_gantt(schedule_json: Path, out_png: Path, instance: str = "ta01"):
    data = json.loads(Path(schedule_json).read_text(encoding="utf-8"))
    makespan, sched = data[instance]
    sched = sorted(sched)
    n_mach = max(s[3] for s in sched) + 1
    n_jobs = max(s[2] for s in sched) + 1
    fig, ax = plt.subplots(figsize=(10, 5.2))
    colors = plt.cm.tab20.colors
    for (s, e, j, m) in sched:
        ax.barh(m, e - s, left=s, height=0.72, color=colors[j % 20],
                edgecolor="white", linewidth=0.4)
        if e - s >= 0.9 * makespan / 45:
            ax.text((s + e) / 2, m, f"J{j}", ha="center", va="center",
                    fontsize=7, color="white")
    ax.set_yticks(range(n_mach))
    ax.set_yticklabels([f"M{m}" for m in range(n_mach)])
    ax.invert_yaxis()
    ax.set_xlabel("time")
    ax.set_title(f"JSSP schedule on {instance}: CP-SAT makespan = {makespan}")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    plt.close(fig)


def make_all(project_root: Path):
    results = project_root / "results"
    cvrp_dir = project_root / "data" / "cvrp"

    sols = json.loads((results / "cvrp_solutions.json").read_text(encoding="utf-8"))
    for i, name in enumerate(["A-n32-k5", "E-n51-k5", "X-n101-k25"]):
        if name in sols:
            plot_cvrp_routes(cvrp_dir / f"{name}.vrp", sols[name],
                             results / f"fig_routes_{name}.png", name)
    plot_cvrp_gap(results / "cvrp_results.csv", results / "fig_gap.png")
    if (results / "cvrp_convergence.csv").exists():
        plot_ils_convergence(results / "cvrp_convergence.csv", results / "cvrp_results.csv",
                             results / "fig_ils_convergence.png")
    plot_tradeoff(results / "cvrp_results.csv", results / "fig_tradeoff.png")

    sched = results / "jssp_schedule.json"
    if sched.exists():
        plot_jssp_gantt(sched, results / "fig_gantt_ta01.png")
