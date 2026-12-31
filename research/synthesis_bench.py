"""Rozszerzenie pomiarów sa_grid. Liczy tylko brakujące punkty siatki."""

import argparse
import random
from pathlib import Path
from time import perf_counter, process_time

from samoloty_najw_zysk.annealing import SAConfig, anneal
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.models import FlightSchedule
from samoloty_najw_zysk.search import improve

from .dense_model import dense_problem, direct_start, verify
from .random_profile import random_profile
from .sa_analysis import read
from .sa_factorial import greedy_dense
from .sa_grid import design
from .sa_study import write_csv
from .synthesis_design import (
    CASES,
    STARTS,
    Setting,
    experiment,
    modes,
    plan_seed,
    seeds,
)

ROOT = Path(__file__).parent
OUT = Path("results/synthesis")


def previous():
    trials = {(t.start, Setting(t.config)): t.label for t in design("200x7")[0]}
    data = {
        (r["label"], int(r["seed"])): r
        for r in read(ROOT / "sa_grid/raw.csv")
        if r["case"] == "200x7"
    }
    return trials, data


def measure(p, s, start, obj, z, dp):
    cfg = obj.cfg
    mode = "classic" if obj.mode == "weighted" else obj.mode
    t = perf_counter()
    tick = process_time()
    if obj.method == "LS10":
        result = improve(
            p,
            s,
            start,
            cfg.steps // 10,
            10,
            random.Random(z),
            weights=cfg.weights,
            moves=mode,
        )
    else:
        result = anneal(p, s, cfg, z, moves=mode)
    cpu = (process_time() - tick) * 1000
    elapsed = (perf_counter() - t) * 1000
    best = result.operating_profit_grosz
    verify(p, result.schedule, best)
    if not schedule_profit_grosz(p, s) <= best <= dp:
        raise ValueError((obj, z, best))
    return {
        "best": best,
        "wall_ms": round(elapsed, 4),
        "cpu_ms": round(cpu, 4),
        "accepted": getattr(result, "accepted_worse", ""),
        "invalid": getattr(result, "invalid", ""),
        "unchanged": getattr(result, "unchanged", ""),
        "best_step": getattr(result, "best_step", ""),
        "source": "new",
    }


def run(folder, case, stage, subset, starts):
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "parts").mkdir(exist_ok=True)
    if stage != "check" and case != "200x7":
        raise ValueError(case)
    p, _ = dense_problem(*map(int, case.split("x")))
    dp = int(
        next(r["dp_grosz"] for r in read(ROOT / "dense/info.csv") if r["case"] == case)
    )
    trials, data = previous()
    choices = (
        {r["start"]: (r["key"], r["thermal"]) for r in read(folder / "choices.csv")}
        if stage == "check"
        else {}
    )
    fixed = {"profit_time": direct_start(p), "empty": FlightSchedule()}
    for name in ("profit_cost", "farthest"):
        fixed[name] = greedy_dense(p, name)
    for z in subset:
        fixed["random"] = random_profile(p, plan_seed(z))
        for start in starts:
            s = fixed[start]
            initial = schedule_profit_grosz(p, s)
            verify(p, s, initial)
            tasks, _ = (
                modes()
                if stage == "modes"
                else experiment(start, *choices[start])
                if stage == "check"
                else experiment(start)
            )
            jobs = list(tasks.items())
            random.Random(z + 775).shuffle(jobs)
            rows = []
            for key, obj in jobs:
                old = trials.get((start, obj)) if stage == "fit" else None
                if stage == "modes" and obj.cfg == SAConfig():
                    # Identyczny punkt pojawił się w serii głównej.
                    continue
                if old:
                    r = data[old, z]
                    if (
                        int(r["initial_grosz"]),
                        int(r["dp_grosz"]),
                        int(r["start_flights"]),
                    ) != (initial, dp, len(s)):
                        raise ValueError("Inny start")
                    result = {
                        "best": int(r["best_grosz"]),
                        "wall_ms": "",
                        "cpu_ms": r["cpu_ms"],
                        "accepted": r["accepted"],
                        "invalid": r["invalid"],
                        "unchanged": r["unchanged"],
                        "best_step": r["best_step"],
                        "source": "sa_grid/" + old,
                    }
                else:
                    result = measure(p, s, start, obj, z, dp)
                rows.append(
                    dict(
                        case=case,
                        stage=stage,
                        start=start,
                        seed=z,
                        profile=plan_seed(z) if start == "random" else "",
                        key=key,
                        initial=initial,
                        start_flights=len(s),
                        dp=dp,
                        **result,
                    )
                )
            write_csv(folder / "parts" / f"{case}-{stage}-{start}-{z}.csv", rows)
            print(case, stage, start, z, len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--stage", choices=["fit", "check", "modes"], default="fit")
    parser.add_argument("--starts", nargs="+", choices=STARTS)
    parser.add_argument("--part", type=int, default=0)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--cases", nargs="+", choices=CASES)
    args = parser.parse_args()
    if not 0 <= args.part < args.jobs:
        parser.error("Wymagane 0 ≤ part < jobs.")
    for c in args.cases or (CASES if args.stage == "check" else ["200x7"]):
        run(
            args.out,
            c,
            args.stage,
            seeds(args.stage)[args.part :: args.jobs],
            args.starts or (STARTS[:2] if args.stage == "modes" else STARTS),
        )
