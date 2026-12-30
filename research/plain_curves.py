"""Średnie przebiegi. Sprawdzamy rekord co 50 propozycji, bez ponownego chłodzenia."""

import argparse
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean

from samoloty_najw_zysk.annealing import anneal
from samoloty_najw_zysk.search import improve

from .dense_model import dense_problem
from .plain_design import DETAILED, PROFILES, design, seeds
from .random_profile import random_profile
from .sa_analysis import read
from .sa_study import write_csv


def study(out):
    configs, index = design("sweep")
    for case in DETAILED:
        p, _ = dense_problem(*map(int, case.split("x")))
        data = []
        for i in PROFILES:
            plan, (seed,) = seeds("sweep", i)
            s = random_profile(p, plan)
            for m in ("SA", "cold", "LS10"):
                key = index["control", m]
                cfg = configs[key].config
                if m == "LS10":
                    r = improve(
                        p,
                        s,
                        "random",
                        cfg.steps // 10,
                        10,
                        random.Random(seed),
                        weights=cfg.weights,
                    )
                    best = current = r.history_grosz[::5]
                else:
                    r = anneal(p, s, cfg, seed, record=True)
                    best = [x.best_grosz for x in r.trace[::50]]
                    current = [x.current_grosz for x in r.trace[::50]]
                for j, (b, c) in enumerate(zip(best, current, strict=True)):
                    data.append(
                        {
                            "case": case,
                            "profile": i,
                            "seed": seed,
                            "run": key,
                            "method": m,
                            "step": 50 * j,
                            "best": b,
                            "current": c,
                        }
                    )
        out.mkdir(exist_ok=True, parents=True)
        write_csv(out / f"curves-{case}.csv", data)
        del p


def check(out):
    rows = {
        (r["case"], r["seed"], r["run"]): r
        for r in read(out / "raw.csv")
        if r["panel"] == "sweep"
    }
    groups = defaultdict(list)
    tasks, index = design("sweep")
    methods = ("SA", "cold", "LS10")
    expected = {
        (i, seeds("sweep", i)[1][0], m, t)
        for i in PROFILES
        for m in methods
        for t in range(0, tasks[index["control", m]].config.steps + 1, 50)
    }
    for case in DETAILED:
        samples = read(out / f"curves-{case}.csv")
        if (
            len(samples) != len(expected)
            or {
                (int(x["profile"]), int(x["seed"]), x["method"], int(x["step"]))
                for x in samples
            }
            != expected
        ):
            raise ValueError(f"Niekompletny przebieg dla {case}")
        for x in samples:
            if x["case"] != case or x["run"] != index["control", x["method"]]:
                raise ValueError("Przebieg nie odpowiada konfiguracji")
            r = rows[case, x["seed"], x["run"]]
            if (
                int(x["step"]) == tasks[x["run"]].config.steps
                and x["best"] != r["best"]
            ):
                raise ValueError("Rekord różni się od biegu bez śladu")
            dp = int(r["dp"])
            groups[case, x["method"], int(x["step"])].append(
                (100 * (1 - int(x["best"]) / dp), 100 * (1 - int(x["current"]) / dp))
            )
    write_csv(
        out / "curves.csv",
        [
            {
                "case": c,
                "method": m,
                "step": t,
                "n": len(v),
                "best_gap": mean(y[0] for y in v),
                "current_gap": mean(y[1] for y in v),
            }
            for (c, m, t), v in groups.items()
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/plain"))
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    if not args.check_only:
        study(args.out)
    if (args.out / "raw.csv").exists():
        check(args.out)
