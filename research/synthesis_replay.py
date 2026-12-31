"""Odtwarza przebiegi do rysunków, bez wliczania ich do liczby niezależnych prób."""

import argparse
from pathlib import Path

from samoloty_najw_zysk.annealing import anneal
from samoloty_najw_zysk.models import FlightSchedule

from .dense_model import dense_problem, direct_start
from .random_profile import random_profile
from .sa_analysis import read
from .sa_study import write_csv
from .synthesis_design import plan, plan_seed, seeds


def replay(folder, starts):
    p, _ = dense_problem(200, 7)
    ref = {
        (r["start"], r["key"], int(r["seed"])): r for r in read(folder / "fit-raw.csv")
    }
    for start in starts:
        rows, details = [], []
        tasks, axes = plan(start)
        panel = [("ref", "base"), ("single", "window"), ("mode", "smart")]
        if start == "empty":
            panel = [
                ("share", 90),
                ("share500", 90),
                ("share200000", 90),
                ("ref", "base"),
            ]
        base = direct_start(p) if start == "profit_time" else FlightSchedule()
        for z in seeds("fit"):
            s = random_profile(p, plan_seed(z)) if start == "random" else base
            for f, v in panel:
                key = axes[f, str(v)]
                obj = tasks[key]
                mode = "classic" if obj.mode == "weighted" else obj.mode
                r = anneal(p, s, obj.cfg, z, moves=mode, record=True)
                old = ref[start, key, z]
                if (int(old["best"]), int(old["initial"])) != (
                    r.operating_profit_grosz,
                    r.trace[0].current_grosz,
                ):
                    raise ValueError((start, key, z))
                for t in r.trace[::30]:
                    rows.append(
                        {
                            "start": start,
                            "key": key,
                            "seed": z,
                            "step": t.step,
                            "best": t.best_grosz,
                            "current": t.current_grosz,
                            "dp": old["dp"],
                        }
                    )
                if start == "empty":
                    first = next(
                        (
                            x
                            for x in r.trace
                            if x.decision in {"accept_worse", "improve", "tie"}
                        ),
                        None,
                    )
                    if first and first.operator != "loop":
                        raise ValueError("Pierwszy ruch z pustego planu")
                    details.append(
                        {
                            "key": key,
                            "seed": z,
                            "first_step": first.step if first else "",
                            "first_delta": first.delta_grosz if first else "",
                            "first_positive": next(
                                (x.step for x in r.trace if x.best_grosz > 0), ""
                            ),
                            "best": old["best"],
                        }
                    )
        write_csv(folder / f"progress-{start}.csv", rows)
        if details:
            write_csv(folder / "launch.csv", details)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/synthesis"))
    parser.add_argument(
        "--starts", nargs="+", default=["profit_time", "random", "empty"]
    )
    args = parser.parse_args()
    replay(args.out, args.starts)
