"""Porównanie czasu i jakości SA oraz LS na wspólnych scenariuszach."""

import argparse
import random
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

from samoloty_najw_zysk.annealing import anneal
from samoloty_najw_zysk.models import FlightSchedule
from samoloty_najw_zysk.search import improve
from samoloty_najw_zysk.weights import OPERATORS

from .dense_model import dense_problem, direct_start, verify
from .random_profile import random_profile
from .sa_analysis import read
from .sa_grid import FULL, SEEDS, design
from .sa_study import write_csv

SCENARIOS = (
    *("only." + op for op in OPERATORS),
    "blend.four",
    "blend.equal",
    "blend.half",
    "blend.retime+window",
    "start.random",
    "start.empty",
    "steps.300",
    "steps.2400",
    "steps.4800",
)
METHODS = ("SA", "LS")


def bench(case, seeds, folder):
    p, _ = dense_problem(*map(int, case.split("x")))
    cfg = {t.label: t for t in design(case)[0]}
    starts = {"profit_time": direct_start(p), "empty": FlightSchedule()}
    ref = {
        (r["label"], int(r["seed"])): r
        for r in read(folder / "raw.csv")
        if r["case"] == case
    }
    for seed in seeds:
        starts["random"] = random_profile(p, 100000 + seed)
        tasks = [(label, m) for label in SCENARIOS for m in METHODS]
        random.Random(seed + 389).shuffle(tasks)
        rows = []
        for label, method in tasks:
            trial = cfg[label]
            conf = trial.config
            start = starts[trial.start]
            original = ref[label, seed]
            dp = int(original["dp_grosz"])
            tick = perf_counter()
            cpu = process_time()
            if method == "LS":
                result = improve(
                    p,
                    start,
                    trial.start,
                    conf.steps // 10,
                    10,
                    random.Random(seed),
                    weights=conf.weights,
                )
            else:
                result = anneal(p, start, conf, seed)
            cpu_ms = (process_time() - cpu) * 1000
            elapsed = (perf_counter() - tick) * 1000
            z = result.operating_profit_grosz
            verify(p, result.schedule, z)
            if not int(original["initial_grosz"]) <= z <= dp or (
                method == "SA" and z != int(original["best_grosz"])
            ):
                raise ValueError((case, seed, label, method))
            rows.append(
                {
                    "case": case,
                    "label": label,
                    "method": method,
                    "seed": seed,
                    "steps": conf.steps,
                    "start": trial.start,
                    "initial_grosz": original["initial_grosz"],
                    "best_grosz": z,
                    "dp_grosz": dp,
                    "gap": round(100 * (dp - z) / dp, 9),
                    "cpu_ms": round(cpu_ms, 5),
                    "wall_ms": round(elapsed, 5),
                }
            )
        write_csv(folder / "parts" / f"context-{case}-{seed}.csv", rows)
        print(case, seed, flush=True)


def combine(folder):
    data = [
        r
        for c in FULL
        for s in SEEDS
        for r in read(folder / "parts" / f"context-{c}-{s}.csv")
    ]
    rows = []
    for case in FULL:
        for label in SCENARIOS:
            row = {"case": case, "label": label}
            z = {}
            for m in METHODS:
                group = [
                    r
                    for r in data
                    if r["case"] == case and r["label"] == label and r["method"] == m
                ]
                z[m] = {int(r["seed"]): int(r["best_grosz"]) for r in group}
                if len(group) != len(SEEDS) or set(z[m]) != set(SEEDS):
                    raise ValueError((case, label, m))
                for metric in ("gap", "cpu_ms", "wall_ms"):
                    row[m + "_" + metric] = median(float(r[metric]) for r in group)
                row[m + "_profit"] = median(z[m].values()) / 100
            diffs = [(z["SA"][s] - z["LS"][s]) / 100 for s in SEEDS]
            rows.append(
                dict(
                    **row,
                    sa_wins=sum(d > 0 for d in diffs),
                    ties=diffs.count(0),
                    ls_wins=sum(d < 0 for d in diffs),
                    median_diff=median(diffs),
                )
            )
    write_csv(folder / "context.csv", data)
    write_csv(folder / "context-summary.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/sa_grid"))
    parser.add_argument("--cases", nargs="+", choices=FULL, default=FULL)
    parser.add_argument("--seeds", nargs="+", choices=SEEDS, type=int, default=SEEDS)
    parser.add_argument("--combine-only", action="store_true")
    args = parser.parse_args()
    (args.out / "parts").mkdir(exist_ok=True, parents=True)
    if not args.combine_only:
        for c in args.cases:
            bench(c, args.seeds, args.out)
    if args.combine_only or (
        tuple(args.cases) == FULL and tuple(args.seeds) == tuple(SEEDS)
    ):
        combine(args.out)
