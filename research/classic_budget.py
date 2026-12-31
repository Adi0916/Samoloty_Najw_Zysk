"""Potwierdzenie przewagi przy krótkich budżetach. Dwa główne starty."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean

from .classic_bench import batch, setup
from .classic_design import grid
from .plain_summary import compare
from .sa_analysis import read
from .sa_study import write_csv
from .synthesis_design import CASES, STARTS, TEST

OUT = Path("results/classic")
BUDGETS = (150, 300, 600)
METHODS = ("SA", "LS10", "cold")


def run(case, jobs):
    tasks, axes = grid()
    subset = {
        f"{n}.{m}": tasks[axes["steps" if m == "SA" else "steps_" + m, str(n)]]
        for n in BUDGETS
        for m in METHODS
    }
    folder = OUT / case
    folder.mkdir(exist_ok=True, parents=True)
    args = [
        (folder, case, "short", s, z, subset, True) for s in STARTS[:2] for z in TEST
    ]
    with ProcessPoolExecutor(
        max_workers=jobs, initializer=setup, initargs=(case,)
    ) as pool:
        list(pool.map(batch, args))
    rows = []
    pairs = []
    for s in STARTS[:2]:
        group = [r for z in TEST for r in read(folder / f"short-{s}-{z}.csv")]
        rows.extend(group)
        for n in BUDGETS:
            samples = {
                m: [
                    dict(r, plan_seed=r["seed"])
                    for r in group
                    if r["key"] == f"{n}.{m}"
                ]
                for m in METHODS
            }
            for m in METHODS[1:]:
                v = compare(samples["SA"], samples[m])
                pairs.append(
                    dict(
                        case=case,
                        start=s,
                        n=n,
                        vs=m,
                        accepted=mean(int(r["accepted_worse"]) for r in samples["SA"]),
                        **v,
                    )
                )
    target = OUT / "tables" / case
    target.mkdir(exist_ok=True, parents=True)
    write_csv(target / "short-raw.csv", rows)
    write_csv(target / "short-pairs.csv", pairs)
    print(case, len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    for c in reversed(CASES):
        run(c, args.jobs)
