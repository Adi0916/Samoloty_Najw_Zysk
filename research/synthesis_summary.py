"""Dobór na 200 × 7. Sprawdzenie na nowych ziarnach i dwóch innych horyzontach."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

from samoloty_najw_zysk.annealing import SAConfig

from .plain_summary import compare
from .sa_analysis import read
from .sa_study import write_csv
from .synthesis_design import CASES, MAIN, STARTS, experiment, modes, plan_seed, seeds

OUT = Path("results/synthesis")


def metadata(case, stage, start, key, setting):
    cfg = setting.cfg
    sa = setting.method == "SA"
    return {
        "case": case,
        "stage": stage,
        "start": start,
        "key": key,
        "method": setting.method,
        "mode": setting.mode,
        "weights": " ".join(str(int(w)) for w in cfg.weights) if cfg.weights else "",
        "steps": cfg.steps,
        "t0": cfg.initial_pln if sa else "",
        "tk": cfg.final_pln if sa else "",
        "cooling": cfg.cooling if sa else "",
        "alpha": cfg.alpha if sa else "",
        "level": cfg.per_level if sa else "",
        "end": cfg.temperature(cfg.steps - 1) if sa else "",
    }


def stats(rows):
    def col(k):
        vals = [float(r[k]) for r in rows if r[k] != ""]
        return mean(vals) if vals else ""

    dp = int(rows[0]["dp"])
    gaps = [100 * (dp - int(r["best"])) / dp for r in rows]
    return {
        "n": len(rows),
        "start_gap": 100 * (1 - col("initial") / dp),
        "gap": mean(gaps),
        "sd": stdev(gaps),
        "start_pln": col("initial") / 100,
        "profit_pln": col("best") / 100,
        "flights_in": col("start_flights"),
        "wall_ms": col("wall_ms"),
        "cpu_ms": col("cpu_ms"),
        "accepted": col("accepted"),
        "invalid": col("invalid"),
        "unchanged": col("unchanged"),
        "best_step": col("best_step"),
        "optima": gaps.count(0),
        "source": rows[0]["source"],
    }


def select(rows):
    eligible = [
        r for r in rows if int(r["steps"]) == 1200 and r["key"] != "control.cold"
    ]
    heat = [r for r in eligible if r["weights"] == " ".join(map(str, MAIN))]

    def winner(group):
        return min(
            group, key=lambda r: (float(r["gap"]), r["key"] != "ref.base", r["key"])
        )

    best = winner(eligible)
    thermal = winner(heat)
    return {
        "start": best["start"],
        "key": best["key"],
        "thermal": thermal["key"],
        "fit_gap": best["gap"],
        "thermal_gap": thermal["gap"],
        "candidates": len(eligible),
        "thermal_candidates": len(heat),
    }


def pairs(group, axis, case, start):
    for left, right in [
        ("tuned", "base"),
        ("thermal", "base"),
        ("tuned", "thermal"),
        ("tuned", "smart"),
        ("tuned", "LS10"),
        ("tuned", "cold"),
    ]:

        def series(k):
            return [dict(r, plan_seed=r["seed"]) for r in group[axis["check", k]]]

        yield dict(
            case=case,
            start=start,
            run=left,
            vs=right,
            **compare(series(left), series(right)),
        )


def combine(folder, stage):
    raw, summary, links, comparisons = [], [], [], []
    choices = (
        {r["start"]: (r["key"], r["thermal"]) for r in read(folder / "choices.csv")}
        if stage == "check"
        else {}
    )
    for case in CASES if stage == "check" else CASES[:1]:
        for start in STARTS[:2] if stage == "modes" else STARTS:
            tasks, index = (
                modes()
                if stage == "modes"
                else experiment(start, *choices[start])
                if stage == "check"
                else experiment(start)
            )
            aliases = {
                k: "mode." + o.mode
                for k, o in tasks.items()
                if stage == "modes" and o.cfg == SAConfig()
            }
            for (f, v), key in index.items():
                links.append(
                    {
                        "case": case,
                        "stage": stage,
                        "start": start,
                        "factor": f,
                        "value": v,
                        "source_stage": "fit" if key in aliases else stage,
                        "key": aliases.get(key, key),
                    }
                )
            groups = defaultdict(list)
            for z in seeds(stage):
                data = read(folder / "parts" / f"{case}-{stage}-{start}-{z}.csv")
                if (
                    len(data) != len(tasks) - len(aliases)
                    or {r["key"] for r in data} != tasks.keys() - aliases.keys()
                ):
                    raise ValueError((case, stage, start, z))
                if (
                    len({(r["initial"], r["start_flights"], r["dp"]) for r in data})
                    != 1
                ):
                    raise ValueError("Inne wejście")
                for r in data:
                    if (
                        r["case"],
                        r["stage"],
                        r["start"],
                        int(r["seed"]),
                        r["profile"],
                    ) != (
                        case,
                        stage,
                        start,
                        z,
                        str(plan_seed(z)) if start == "random" else "",
                    ):
                        raise ValueError("Błędna identyfikacja")
                    if not int(r["initial"]) <= int(r["best"]) <= int(r["dp"]):
                        raise ValueError("Błędny zysk")
                    raw.append(r)
                    groups[r["key"]].append(r)
            for key, setting in tasks.items():
                if key not in aliases:
                    summary.append(
                        {
                            **metadata(case, stage, start, key, setting),
                            **stats(groups[key]),
                        }
                    )
            if stage == "check":
                comparisons.extend(pairs(groups, index, case, start))
    for label, rows in [("axes", links), ("raw", raw), ("summary", summary)]:
        write_csv(folder / f"{stage}-{label}.csv", rows)
    if stage == "fit":
        selected = [select([r for r in summary if r["start"] == s]) for s in STARTS]
        write_csv(folder / "choices.csv", selected)
    if stage == "check":
        write_csv(folder / "pairs.csv", comparisons)
    print(stage, len(raw), len(summary), sum(r["source"] == "new" for r in raw))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--stage", choices=["fit", "modes", "check"], required=True)
    args = parser.parse_args()
    combine(args.out, args.stage)
