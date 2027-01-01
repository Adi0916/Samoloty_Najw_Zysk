"""Łączy pełne serie SA, kontroluje powtórzenia i porównuje pary ziaren."""

import argparse
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, quantiles, stdev

from samoloty_najw_zysk.weights import OPERATORS

from .sa_analysis import read
from .sa_grid import CASES, FULL, SEEDS, design
from .sa_study import write_csv


def summarize(case, trial, rows, baseline):
    cfg = trial.config

    def column(key):
        return [float(r[key]) for r in rows]

    gaps = column("gap")
    lo, hi = quantiles(gaps, n=10, method="inclusive")[::8]
    diffs = [
        (int(r["best_grosz"]) - int(b["best_grosz"])) / 100
        for r, b in zip(rows, baseline, strict=True)
    ]
    rng = random.Random(920)
    boot = sorted(
        sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(5000)
    )
    return {
        "case": case,
        "label": trial.label,
        "start": trial.start,
        "weights": " ".join(str(int(w)) for w in cfg.weights),
        "steps": cfg.steps,
        "t0": cfg.initial_pln,
        "tk": cfg.final_pln,
        "curve": cfg.cooling,
        "level": cfg.per_level,
        "alpha": cfg.alpha,
        "end": round(cfg.temperature(cfg.steps - 1), 5),
        "n": len(rows),
        "gap": median(gaps),
        "p10": lo,
        "p90": hi,
        "sd": stdev(gaps),
        "mean_gap": mean(gaps),
        "best_gap": min(gaps),
        "worst_gap": max(gaps),
        "initial": median(column("initial_grosz")) / 100,
        "profit": median(column("best_grosz")) / 100,
        "dp": int(rows[0]["dp_grosz"]) / 100,
        "cpu_ms": median(column("cpu_ms")),
        "flights": median(column("flights")),
        "record_step": median(column("best_step")),
        "invalid": 100 * mean(column("invalid")) / cfg.steps,
        "unchanged": 100 * mean(column("unchanged")) / cfg.steps,
        "improved": mean(column("improved")),
        "accepted": mean(column("accepted")),
        "worse": mean(column("worse")),
        "drawdown": mean(
            (int(r["best_grosz"]) - int(r["final_grosz"])) / 100 for r in rows
        ),
        "wins": sum(d > 0 for d in diffs),
        "ties": diffs.count(0),
        "losses": sum(d < 0 for d in diffs),
        "mean_diff": mean(diffs),
        "ci_low": boot[124],
        "ci_high": boot[4874],
        "optima": sum(g == 0 for g in gaps),
    }


def combine(out):
    data, summary, groups = [], [], []
    info = {r["case"]: r for r in read(Path(__file__).with_name("dense") / "info.csv")}
    for case in CASES:
        trials, mapping = design(case)
        configs = {t.label: t.config for t in trials}
        results = defaultdict(list)
        for seed in SEEDS:
            rows = read(out / "parts" / f"{case}-{seed}.csv")
            if len(rows) != len(configs) or set(configs) != {r["label"] for r in rows}:
                raise ValueError((case, seed))
            for r in rows:
                cfg = configs[r["label"]]
                if (
                    int(r["seed"]) != seed
                    or r["dp_grosz"] != info[case]["dp_grosz"]
                    or sum(int(r[m]) for m in OPERATORS) != cfg.steps
                    or sum(
                        int(r[m])
                        for m in ("invalid", "unchanged", "improved", "tied", "worse")
                    )
                    != cfg.steps
                ):
                    raise ValueError((case, seed, r["label"]))
                results[r["label"]].append(r)
        for t in trials:
            rows = results[t.label]
            data.extend(dict(case=case, **r) for r in rows)
            summary.append(summarize(case, t, rows, results["blend.half"]))
        groups.extend(
            {"case": case, "group": g, "value": v, "label": l} for g, v, l in mapping
        )
        print(case, len(trials), flush=True)
    ref = {
        (r["case"], r["seed"]): r["best_grosz"]
        for r in data
        if r["label"] == "blend.half"
    }
    for r in read(out / "progress.csv"):
        if (
            r["case"] in FULL
            and r["step"] == "1200"
            and ref[r["case"], r["seed"]] != r["best_grosz"]
        ):
            raise ValueError("Niezgodny zapis trajektorii")
    write_csv(out / "raw.csv", data)
    write_csv(out / "summary.csv", summary)
    write_csv(out / "groups.csv", groups)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/sa_grid"))
    combine(parser.parse_args().out)
