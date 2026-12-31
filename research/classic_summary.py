"""Agregacja, dopasowanie kontrolne i przedziały z 5 000 losowań parami."""

from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

from .classic_design import grid, select_runs, validation
from .plain_summary import compare
from .sa_analysis import read
from .sa_study import write_csv
from .synthesis_design import CASES, STARTS, Setting, plan_seed, seeds
from .synthesis_summary import metadata

OUT = Path("results/classic")


def aggregate(case, folder=OUT):
    result = {
        name: [] for name in ("summary", "raw", "axes", "pairs", "choices", "effects")
    }
    dp = next(
        r["dp_grosz"]
        for r in read(Path(__file__).parent / "dense/info.csv")
        if r["case"] == case
    )
    for start in STARTS:
        tasks, axes = grid()
        for stage in ("fit", "check"):
            groups = defaultdict(list)
            for z in seeds(stage):
                data = read(folder / case / f"{stage}-{start}-{z}.csv")
                if len(data) != len(tasks) or {r["key"] for r in data} != set(tasks):
                    raise ValueError(f"Brak konfiguracji {case} {start} {z}")
                if len({(r["initial"], r["start_flights"]) for r in data}) != 1:
                    raise ValueError("Inny start")
                for r in data:
                    if (
                        r["case"],
                        r["stage"],
                        r["start"],
                        r["dp"],
                        int(r["seed"]),
                        r["profile"],
                    ) != (
                        case,
                        stage,
                        start,
                        dp,
                        z,
                        str(plan_seed(z)) if start == "random" else "",
                    ):
                        raise ValueError("Nieprawidłowa para")
                    groups[r["key"]].append(dict(r, plan_seed=z))
                result["raw"].extend(data)
            if stage == "fit":
                thermal, full = select_runs([r for g in groups.values() for r in g])
                result["choices"].append(
                    {"case": case, "start": start, "thermal": thermal, "full": full}
                )
            scores = {}
            for key, trial in tasks.items():
                runs = groups[key]
                gaps = [100 * (int(dp) - int(r["best"])) / int(dp) for r in runs]
                scores[key] = mean(gaps)
                item = metadata(
                    case,
                    stage,
                    start,
                    key,
                    Setting(
                        trial.config,
                        method=trial.method if trial.method.startswith("LS") else "SA",
                    ),
                )
                item.update(
                    method=trial.method,
                    mix=trial.mix,
                    n=len(runs),
                    gap=mean(gaps),
                    sd=stdev(gaps),
                )
                for field in (
                    "best",
                    "initial",
                    "wall_ms",
                    "cpu_ms",
                    "worse",
                    "accepted_worse",
                    "invalid",
                    "unchanged",
                    "best_step",
                    "flights",
                ):
                    item[field] = (
                        mean(float(r[field]) for r in runs) if runs[0][field] else ""
                    )
                result["summary"].append(item)
            curves = defaultdict(list)
            for (factor, value), key in axes.items():
                result["axes"].append(
                    {
                        "case": case,
                        "start": start,
                        "stage": stage,
                        "factor": factor,
                        "value": value,
                        "key": key,
                    }
                )
                curves[factor].append((scores[key], value))
            if stage == "fit":
                for factor, points in curves.items():
                    low, x = min(points)
                    high, y = max(points)
                    result["effects"].append(
                        {
                            "case": case,
                            "start": start,
                            "factor": factor,
                            "best": x,
                            "worst": y,
                            "min_gap": low,
                            "max_gap": high,
                            "spread_pp": high - low,
                        }
                    )
                tasks, axes = validation(thermal, full)
            else:
                for run in ("base", "thermal", "full"):
                    for vs in ("LS10", "LS1", "cold", "base"):
                        if run == "base" and vs == "base":
                            continue
                        left = groups[axes["check", run]]
                        right = groups[
                            axes["check", "base" if vs == "base" else run + "." + vs]
                        ]
                        result["pairs"].append(
                            dict(
                                case=case,
                                start=start,
                                run=run,
                                vs=vs,
                                **compare(left, right),
                            )
                        )
    target = folder / "tables" / case
    target.mkdir(exist_ok=True, parents=True)
    for name, rows in result.items():
        write_csv(target / (name + ".csv"), rows)
    print(case, len(result["raw"]), flush=True)


if __name__ == "__main__":
    for c in CASES:
        aggregate(c)
