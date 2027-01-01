"""Benchmark rozłącznych profili losowych. Jeden plik na instancję i profil."""

import argparse
import random
from pathlib import Path
from time import perf_counter, process_time

from samoloty_najw_zysk.annealing import anneal
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.search import improve

from .dense_model import dense_problem, verify
from .plain_design import DETAILED, PANELS, PROFILES, SIZES, design, seeds
from .random_profile import random_profile
from .sa_analysis import read
from .sa_study import write_csv


def run_trial(p, start, seed, trial, dp, initial, start_name="random"):
    cfg = trial.config
    clock = perf_counter()
    tick = process_time()
    if trial.method.startswith("LS"):
        group = int(trial.method[2:])
        result = improve(
            p,
            start,
            start_name,
            cfg.steps // group,
            group,
            random.Random(seed),
            weights=cfg.weights,
        )
    else:
        result = anneal(p, start, cfg, seed)
    cpu = (process_time() - tick) * 1000
    wall = (perf_counter() - clock) * 1000
    score = result.operating_profit_grosz
    verify(p, result.schedule, score)
    if not initial <= score <= dp:
        raise ValueError("Niespójny zysk")
    if trial.method == "cold" and result.accepted_worse:
        raise ValueError("Akceptacja straty w kontroli")
    return dict(
        best=score,
        gap=round(100 * (dp - score) / dp, 9),
        flights=len(result.schedule),
        cpu_ms=round(cpu, 4),
        wall_ms=round(wall, 4),
        **{
            f: getattr(result, f, "")
            for f in (
                "best_step",
                "worse",
                "accepted_worse",
                "tied",
                "invalid",
                "unchanged",
                "improved",
                "final_grosz",
            )
        },
    )


def study(case, profiles, panels, folder):
    p, _ = dense_problem(*map(int, case.split("x")))
    dp = int(
        next(
            r["dp_grosz"]
            for r in read(Path(__file__).with_name("dense") / "info.csv")
            if r["case"] == case
        )
    )
    for profile in profiles:
        for panel in panels:
            if panel != "validation" and case not in DETAILED:
                continue
            tasks, _ = design(panel)
            plan_seed, search_seeds = seeds(panel, profile)
            start = random_profile(p, plan_seed)
            initial = schedule_profit_grosz(p, start)
            verify(p, start, initial)
            if not start.flights:
                raise ValueError("Pusty profil")
            rows = []
            for seed in search_seeds:
                order = list(tasks)
                random.Random(901000 + seed).shuffle(order)
                for key in order:
                    r = run_trial(p, start, seed, tasks[key], dp, initial)
                    rows.append(
                        dict(
                            panel=panel,
                            case=case,
                            profile=profile,
                            plan_seed=plan_seed,
                            seed=seed,
                            run=key,
                            dp=dp,
                            initial=initial,
                            start_flights=len(start),
                            **r,
                        )
                    )
            write_csv(folder / f"{panel}-{case}-{profile}.csv", rows)
            print(case, profile, panel, len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/plain/parts"))
    parser.add_argument("--cases", nargs="+", choices=SIZES, default=SIZES)
    parser.add_argument(
        "--profiles", nargs="+", choices=PROFILES, type=int, default=PROFILES
    )
    parser.add_argument("--panels", nargs="+", choices=PANELS, default=PANELS)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for c in args.cases:
        study(c, args.profiles, args.panels, args.out)
