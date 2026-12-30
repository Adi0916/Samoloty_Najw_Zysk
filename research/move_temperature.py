"""Wpływ temperatury przy ruchu window. Dodatkowe przebiegi dla dwóch instancji."""

import argparse
from pathlib import Path
from statistics import median

from samoloty_najw_zysk.annealing import SAConfig, anneal

from .dense_model import dense_problem, direct_start, verify
from .move_bench import BASE, SEEDS
from .sa_analysis import read
from .sa_study import write_csv


def study(out):
    out.mkdir(exist_ok=True, parents=True)
    rows = []
    for n, days in ((200, 7), (1000, 30)):
        case = f"{n}x{days}"
        p, _ = dense_problem(n, days)
        start = direct_start(p)
        optimum = int(
            next(r["dp_grosz"] for r in read(BASE / "info.csv") if r["case"] == case)
        )
        for t in (0.00001, 500, 10000, 50000):
            cfg = SAConfig(initial_pln=t, final_pln=min(t, 100))
            group = []
            for seed in SEEDS:
                r = anneal(p, start, cfg, seed, moves="window")
                z = r.operating_profit_grosz
                verify(p, r.schedule, z)
                if z > optimum or (t < 1 and r.accepted_worse):
                    raise ValueError(case)
                group.append(
                    dict(
                        case=case,
                        seed=seed,
                        t0=t,
                        tk=cfg.final_pln,
                        profit_grosz=z,
                        dp_grosz=optimum,
                        gap_pct=round(100 * (1 - z / optimum), 9),
                        worse=r.worse,
                        accepted_worse=r.accepted_worse,
                        ties=r.tied,
                        best_step=r.best_step,
                    )
                )
            print(
                case,
                t,
                median(r["gap_pct"] for r in group),
                sum(r["accepted_worse"] for r in group),
                flush=True,
            )
            rows.extend(group)
        del p
    write_csv(out / "temperature.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/moves"))
    study(parser.parse_args().out)
