"""Jednakowe doświadczenia dla trzech instancji, bez zapisu śladu w pomiarze."""

import argparse
import random
from pathlib import Path

from samoloty_najw_zysk.annealing import SAConfig
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.models import FlightSchedule

from .dense_model import dense_problem, direct_start, verify
from .random_profile import random_profile
from .sa_analysis import read
from .sa_factorial import greedy_dense
from .sa_study import write_csv
from .synthesis_bench import measure
from .synthesis_design import (
    CASES,
    STARTS,
    Setting,
    experiment,
    modes,
    plan,
    plan_seed,
    seeds,
)

ROOT = Path(__file__).parent
OUT = Path("results/networks")


def jobs(start, stage, choice=None):
    if stage == "check":
        return experiment(start, *choice)[0]
    if stage == "modes":
        return {k: x for k, x in modes()[0].items() if x.cfg != SAConfig()}
    tasks = plan(start)[0]
    if stage == "fit":
        return tasks
    cold = SAConfig(
        initial_pln=1e-5, final_pln=1e-5, weights=tasks["mix.four"].cfg.weights
    )
    extra = {
        "four.cold": Setting(cold),
        "four.linear": Setting(
            SAConfig(initial_pln=200000, cooling="linear", weights=cold.weights)
        ),
    }
    for k in ("ref.base", "mix.four", "mode.smart", "mode.window"):
        obj = tasks[k]
        extra["ls." + k] = Setting(obj.cfg, obj.mode, "LS10")
    return extra


def run(folder, case, stages, subset, starts, refresh=False):
    parts = folder / "parts"
    parts.mkdir(exist_ok=True, parents=True)
    p, _ = dense_problem(*map(int, case.split("x")))
    dp = int(
        next(r["dp_grosz"] for r in read(ROOT / "dense/info.csv") if r["case"] == case)
    )
    choices = (
        {
            r["start"]: (r["key"], r["thermal"])
            for r in read(folder / case / "choices.csv")
            if r["case"] == case
        }
        if "check" in stages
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
            for stage in stages:
                if stage in ("modes", "context") and start not in STARTS[:2]:
                    continue
                path = parts / f"{case}-{stage}-{start}-{z}.csv"
                tasks = jobs(start, stage, choices.get(start))
                if (
                    not refresh
                    and path.exists()
                    and stage != "check"
                    and {r["key"] for r in read(path)} == set(tasks)
                ):
                    continue
                todo = list(tasks.items())
                random.Random(z + 775).shuffle(todo)
                rows = []
                for key, obj in todo:
                    result = measure(p, s, start, obj, z, dp)
                    result["source"] = "solver"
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
                write_csv(path, rows)
                print(case, stage, start, z, len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument(
        "--stages",
        nargs="+",
        choices=["fit", "modes", "context", "check"],
        default=["fit", "modes", "context"],
    )
    parser.add_argument("--starts", nargs="+", choices=STARTS, default=STARTS)
    parser.add_argument("--part", type=int, default=0)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    args = parser.parse_args()
    if not 0 <= args.part < args.jobs or (
        "check" in args.stages and len(args.stages) > 1
    ):
        parser.error("Sprawdź zakres części i oddziel etap check.")
    for c in args.cases:
        run(
            args.out,
            c,
            args.stages,
            seeds(args.stages[0])[args.part :: args.jobs],
            args.starts,
            args.refresh,
        )
