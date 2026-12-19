"""Command line entry point:  python -m orbench {cvrp,jssp,plots}"""
from __future__ import annotations

import argparse
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(prog="orbench",
                                     description="CVRP / JSSP benchmark harness")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("cvrp", help="run CVRP benchmark (CVRPLIB instances)")
    p.add_argument("--instances", default="data/cvrp")
    p.add_argument("--seeds", type=int, default=5)
    p.add_argument("--time-limit", type=float, default=3.0, help="OR-Tools time limit (s)")
    p.add_argument("--out", default="results")

    p = sub.add_parser("jssp", help="run JSSP benchmark (Taillard instances)")
    p.add_argument("--instances", default="data/jssp")
    p.add_argument("--time-limit", type=float, default=10.0, help="CP-SAT time limit (s)")
    p.add_argument("--out", default="results")

    p = sub.add_parser("plots", help="rebuild figures from results/")
    p.add_argument("--out", default="results")
    args = parser.parse_args(argv)

    if args.cmd == "cvrp":
        from .cvrp.bench import benchmark_cvrp
        paths = sorted(Path(args.instances).glob("*.vrp"))
        rows = benchmark_cvrp(paths, seeds=args.seeds, time_limit_s=args.time_limit,
                              results_dir=args.out)
        for r in rows:
            print(f"{r['instance']:<12}{r['method']:<10}cost={r['cost_mean']:<9}"
                  f"gap={r['gap_mean_pct']:<6}time={r['time_mean_s']}")
    elif args.cmd == "jssp":
        from .jssp.bench import benchmark_jssp
        paths = [p for p in sorted(Path(args.instances).glob("*.txt"))]
        rows = benchmark_jssp(paths, time_limit_s=args.time_limit, results_dir=args.out)
        for r in rows:
            print(f"{r['instance']:<8}{r['method']:<8}makespan={r['makespan']:<6}"
                  f"gap={r['gap_pct']:<7}time={r['time_s']}")
    elif args.cmd == "plots":
        from .viz import make_all
        root = Path.cwd()
        make_all(root)
        print("figures written to", root / "results")


if __name__ == "__main__":
    main()
