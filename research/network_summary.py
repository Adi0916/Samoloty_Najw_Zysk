"""Łączenie identycznych paneli. Nastawy wybieramy oddzielnie dla sieci i startu."""

import argparse
from collections import defaultdict
from pathlib import Path

from samoloty_najw_zysk.annealing import SAConfig

from .network_bench import jobs
from .sa_analysis import read
from .sa_study import write_csv
from .synthesis_design import CASES, STARTS, experiment, modes, plan, plan_seed, seeds
from .synthesis_summary import metadata, pairs, select, stats

OUT = Path("results/networks")
STAGES = ("fit", "modes", "context", "check")


def factor_map(stage, start, choice):
    if stage == "context":
        return {("context", k): k for k in jobs(start, stage)}
    if stage == "modes":
        return modes()[1]
    if stage == "fit":
        return plan(start)[1]
    return experiment(start, *choice)[1]


def verify_part(part, case, stage, start, z, tasks, inputs, dp):
    if len(part) != len(tasks) or {r["key"] for r in part} != set(tasks):
        raise ValueError(f"Niekompletny panel {case} {stage} {start} {z}")
    for r in part:
        if (r["case"], r["stage"], r["start"], int(r["seed"]), r["profile"]) != (
            case,
            stage,
            start,
            z,
            str(plan_seed(z)) if start == "random" else "",
        ):
            raise ValueError("Inna para ziaren lub instancja")
        sig = r["initial"], r["start_flights"]
        if inputs.setdefault((start, z), sig) != sig or int(r["dp"]) != dp:
            raise ValueError("Inny start lub wzorzec DP")
        if not int(r["initial"]) <= int(r["best"]) <= dp or float(r["wall_ms"]) <= 0:
            raise ValueError("Wynik lub czas poza zakresem")
        if tasks[r["key"]].cfg.initial_pln == 1e-5 and int(r["accepted"]):
            raise ValueError("Kontrola przyjęła stratę")


def combine(folder, case, check=False):
    target = folder / case
    target.mkdir(exist_ok=True, parents=True)
    inputs = {}
    dp = int(
        next(
            r["dp_grosz"]
            for r in read(Path(__file__).parent / "dense/info.csv")
            if r["case"] == case
        )
    )
    choices = (
        {r["start"]: (r["key"], r["thermal"]) for r in read(target / "choices.csv")}
        if check
        else {}
    )
    for stage in ("check",) if check else STAGES[:3]:
        raw, summary, links, comparisons = [], [], [], []
        for start in STARTS[:2] if stage in ("modes", "context") else STARTS:
            choice = choices.get(start)
            tasks = jobs(start, stage, choice)
            axis = factor_map(stage, start, choice)
            aliases = (
                {
                    k: "mode." + o.mode
                    for k, o in modes()[0].items()
                    if o.cfg == SAConfig()
                }
                if stage == "modes"
                else {}
            )
            for (f, v), key in axis.items():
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
                part = read(folder / "parts" / f"{case}-{stage}-{start}-{z}.csv")
                verify_part(part, case, stage, start, z, tasks, inputs, dp)
                raw.extend(part)
                for r in part:
                    groups[r["key"]].append(r)
            for key, setting in tasks.items():
                summary.append(
                    {**metadata(case, stage, start, key, setting), **stats(groups[key])}
                )
            if check:
                comparisons.extend(pairs(groups, axis, case, start))
        for label, rows in [("axes", links), ("raw", raw), ("summary", summary)]:
            write_csv(target / f"{stage}-{label}.csv", rows)
        if stage == "fit":
            selected = [
                {"case": case, **select([r for r in summary if r["start"] == s])}
                for s in STARTS
            ]
            write_csv(target / "choices.csv", selected)
        if check:
            write_csv(target / "pairs.csv", comparisons)
        print(case, stage, len(raw), len(summary))


def effects(folder):
    """Zestawienie przekrojów po stałych punktach odniesienia, łącznie z auto."""
    result = []
    for case in CASES:
        target = folder / case
        summary = {
            (r["stage"], r["start"], r["key"]): r
            for stage in STAGES[:2]
            for r in read(target / f"{stage}-summary.csv")
        }
        groups = defaultdict(list)
        for stage in STAGES[:2]:
            for r in read(target / f"{stage}-axes.csv"):
                s = r["start"]
                row = summary[r["source_stage"], s, r["key"]]
                groups[s, r["factor"]].append((float(row["gap"]), r["value"]))
        for (start, factor), points in groups.items():
            if len(points) < 2:
                continue
            low, x = min(points)
            high, y = max(points)
            result.append(
                {
                    "case": case,
                    "start": start,
                    "factor": factor,
                    "points": len(points),
                    "best_setting": x,
                    "min_gap": low,
                    "worst_setting": y,
                    "max_gap": high,
                    "spread_pp": high - low,
                }
            )
    write_csv(folder / "effects.csv", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for c in args.cases:
        combine(args.out, c, args.check)
    if set(args.cases) == set(CASES):
        effects(args.out)
