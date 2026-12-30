"""Porównanie mechanizmu akceptacji przy identycznej procedurze generowania sąsiadów."""

import argparse
from pathlib import Path
from statistics import median

from samoloty_najw_zysk.annealing import SAConfig, anneal

from .dense_model import dense_problem, direct_start, verify
from .move_bench import BASE, SEEDS
from .random_profile import random_profile
from .sa_analysis import read
from .sa_study import write_csv

CASES = ("200x7", "1000x30")
SETTINGS = {
    "cold": SAConfig(initial_pln=0.00001, final_pln=0.00001),
    "base": SAConfig(),
    "hot": SAConfig(initial_pln=50000),
    "pulse": SAConfig(initial_pln=100000, alpha=0.85),
}


def study(out, case, random_start=False):
    p, _ = dense_problem(*map(int, case.split("x")))
    start = direct_start(p)
    dp = int(next(r["dp_grosz"] for r in read(BASE / "info.csv") if r["case"] == case))
    rows = []
    modes = ("window",) if random_start else ("classic", "replace", "window")
    for mode in modes:
        for seed in SEEDS:
            if random_start:
                start = random_profile(p, 100000 + seed)
            for name, cfg in SETTINGS.items():
                r = anneal(p, start, cfg, seed, record=True, moves=mode)
                z = r.operating_profit_grosz
                verify(p, r.schedule, z)
                if z > dp or (name == "cold" and r.accepted_worse):
                    raise ValueError((case, mode, seed, name))
                losses = [-s.delta_grosz for s in r.trace if (s.delta_grosz or 0) < 0]
                first = next(
                    (s.step for s in r.trace if s.decision == "accept_worse"), 0
                )
                rows.append(
                    {
                        "case": case,
                        "mode": mode,
                        "seed": seed,
                        "setting": name,
                        "profit_grosz": z,
                        "gap_pct": round(100 * (dp - z) / dp, 9),
                        "worse": len(losses),
                        "accepted": r.accepted_worse,
                        "median_loss_pln": median(losses) / 100 if losses else "",
                        "first_loss_step": first,
                        "best_step": r.best_step,
                        "later_record": int(0 < first < r.best_step),
                        "end_drawdown_pln": (z - r.final_grosz) / 100,
                    }
                )
        print(case, mode, flush=True)
    prefix = "random-acceptance" if random_start else "acceptance"
    write_csv(out / f"{prefix}-{case}.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/moves"))
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    parser.add_argument("--random-start", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for c in args.cases:
        study(args.out, c, args.random_start)
