"""Powtarzalny pomiar bez okna. Każdy worker przechowuje jedną sieć."""

import argparse
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.models import FlightSchedule

from .classic_design import grid, select_runs, validation
from .dense_model import dense_problem, direct_start, verify
from .plain_bench import run_trial
from .random_profile import random_profile
from .sa_analysis import read
from .sa_factorial import greedy_dense
from .sa_study import write_csv
from .synthesis_design import CASES, STARTS, plan_seed, seeds

OUT = Path("results/classic")
ROOT = Path(__file__).parent


def setup(case):
    global problem, fixed, dp
    problem, _ = dense_problem(*map(int, case.split("x")))
    dp = int(
        next(r["dp_grosz"] for r in read(ROOT / "dense/info.csv") if r["case"] == case)
    )
    fixed = {"profit_time": direct_start(problem), "empty": FlightSchedule()}
    for name in ("farthest", "profit_cost"):
        fixed[name] = greedy_dense(problem, name)


def batch(args):
    folder, case, stage, start, z, tasks, refresh = args
    path = folder / f"{stage}-{start}-{z}.csv"
    if stage == "fit" and not refresh and path.exists():
        saved = read(path)
        if len(saved) == len(tasks) and {r["key"] for r in saved} == set(tasks):
            return
    profile = plan_seed(z) if start == "random" else ""
    s = random_profile(problem, profile) if profile else fixed[start]
    initial = schedule_profit_grosz(problem, s)
    verify(problem, s, initial)
    order = list(tasks)
    random.Random(z + 775).shuffle(order)
    rows = []
    for k in order:
        measurement = run_trial(problem, s, z, tasks[k], dp, initial, start_name=start)
        rows.append(
            dict(
                case=case,
                stage=stage,
                start=start,
                seed=z,
                profile=profile,
                key=k,
                initial=initial,
                start_flights=len(s),
                dp=dp,
                **measurement,
            )
        )
    temp = path.with_suffix(".tmp")
    write_csv(temp, rows)
    temp.replace(path)


def run(case, jobs, refresh):
    folder = OUT / case
    folder.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(
        max_workers=jobs, initializer=setup, initargs=(case,)
    ) as pool:
        for stage in ("fit", "check"):
            args = []
            for name in STARTS:
                if stage == "fit":
                    tasks, _ = grid()
                else:
                    rows = [
                        r
                        for z in seeds("fit")
                        for r in read(folder / f"fit-{name}-{z}.csv")
                    ]
                    tasks, _ = validation(*select_runs(rows))
                for z in seeds(stage):
                    args.append((folder, case, stage, name, z, tasks, refresh))
            for i, _ in enumerate(pool.map(batch, args), 1):
                if i % 10 == 0:
                    print(case, stage, i, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument(
        "--cases", nargs="+", choices=CASES, default=("1000x30", "200x7", "200x1")
    )
    a = parser.parse_args()
    for c in a.cases:
        run(c, a.jobs, a.refresh)
