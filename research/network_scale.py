"""Rozmiar sieci i horyzont przy ustalonych wagach W50."""

import argparse
from pathlib import Path

from samoloty_najw_zysk.calculations import schedule_profit_grosz

from .dense_model import dense_problem, direct_start
from .network_bench import OUT, ROOT, measure
from .random_profile import random_profile
from .sa_analysis import read
from .sa_grid import CASES as FULL
from .sa_study import write_csv
from .synthesis_design import CASES, SEEDS, Setting, plan_seed


def run(folder, case):
    p, _ = dense_problem(*map(int, case.split("x")))
    dp = int(
        next(r["dp_grosz"] for r in read(ROOT / "dense/info.csv") if r["case"] == case)
    )
    fixed = direct_start(p)
    rows = []
    for z in SEEDS:
        for start, s in (
            ("profit_time", fixed),
            ("random", random_profile(p, plan_seed(z))),
        ):
            result = measure(p, s, start, Setting(), z, dp)
            rows.append(
                {
                    "case": case,
                    "start": start,
                    "seed": z,
                    "profile": plan_seed(z) if start == "random" else "",
                    "initial": schedule_profit_grosz(p, s),
                    "best": result["best"],
                    "dp": dp,
                    "wall_ms": result["wall_ms"],
                    "cpu_ms": result["cpu_ms"],
                }
            )
    write_csv(folder / f"scale-{case}.csv", rows)
    print(case, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for c in FULL:
        if c not in CASES:
            run(args.out, c)
