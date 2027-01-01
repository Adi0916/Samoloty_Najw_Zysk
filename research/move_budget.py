"""Krzywe jakości względem liczby prób i sparowane porównanie trybów."""

import argparse
import random
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from .dense_model import dense_problem, direct_start, verify
from .move_bench import BASE, SEEDS, SOLVERS, execute
from .sa_analysis import read
from .sa_study import write_csv


def budgets(out, case):
    n, days = map(int, case.split("x"))
    p, _ = dense_problem(n, days)
    s = direct_start(p)
    dp = int(next(r["dp_grosz"] for r in read(BASE / "info.csv") if r["case"] == case))
    rows = []
    for seed in SEEDS:
        tasks = [(b, m) for b in (300, 600, 1200, 2400) for m in SOLVERS]
        random.Random(801 + seed).shuffle(tasks)
        for b, m in tasks:
            tick = perf_counter()
            result = execute(p, s, m, "window", seed, b)
            ms = (perf_counter() - tick) * 1000
            value = result.operating_profit_grosz
            verify(p, result.schedule, value)
            if value > dp:
                raise ValueError(case)
            rows.append(
                dict(
                    case=case,
                    method=m,
                    seed=seed,
                    attempts=b,
                    profit_grosz=value,
                    dp_grosz=dp,
                    gap_pct=round(100 * (dp - value) / dp, 9),
                    ms=round(ms, 4),
                )
            )
        if seed % 5 == 4:
            print(case, seed, flush=True)
    write_csv(out / f"budget-{case}.csv", rows)


def paired(out):
    data = read(out / "raw.csv")
    rows = []
    for case in sorted({r["case"] for r in data}):
        scores = {
            (r["method"], r["mode"], int(r["seed"])): int(r["profit_grosz"])
            for r in data
            if r["case"] == case
        }
        for a, b in [
            (("LS", "window"), ("LS", "classic")),
            (("SA500", "window"), ("SA500", "classic")),
            (("LS", "window"), ("SA500", "window")),
        ]:
            diff = [(scores[(*a, s)] - scores[(*b, s)]) / 100 for s in SEEDS]
            rng = random.Random(42)
            boot = sorted(
                sum(rng.choices(diff, k=len(diff))) / len(diff) for _ in range(10000)
            )
            rows.append(
                dict(
                    case=case,
                    A="-".join(a),
                    B="-".join(b),
                    wins=sum(x > 0 for x in diff),
                    ties=diff.count(0),
                    losses=sum(x < 0 for x in diff),
                    mean_diff=round(mean(diff), 2),
                    median_diff=round(median(diff), 2),
                    lo=round(boot[249], 2),
                    hi=round(boot[9749], 2),
                )
            )
    write_csv(out / "paired.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/moves"))
    parser.add_argument(
        "--case", choices=("200x7", "1000x30", "paired", "all"), default="all"
    )
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for case in ("1000x30", "200x7", "paired"):
        if args.case in ("all", case):
            if case == "paired":
                paired(args.out)
            else:
                budgets(args.out, case)
