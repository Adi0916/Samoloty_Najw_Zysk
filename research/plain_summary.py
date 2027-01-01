"""Średnie z równą wagą profili. Porównania po wspólnym starcie i ziarnie."""

import argparse
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

from .plain_design import DETAILED, PANELS, PROFILES, SIZES, design, seeds
from .sa_analysis import read
from .sa_study import write_csv


def summarize(rows):
    def avg(field):
        vals = [float(r[field]) for r in rows if r[field] != ""]
        return mean(vals) if vals else ""

    gaps = [float(r["gap"]) for r in rows]
    return {
        "n": len(rows),
        "profiles": len({r["plan_seed"] for r in rows}),
        "start_pln": avg("initial") / 100,
        "profit_pln": avg("best") / 100,
        "gap": mean(gaps),
        "sd": stdev(gaps),
        "cpu_ms": avg("cpu_ms"),
        "wall_ms": avg("wall_ms"),
        "flights": avg("flights"),
        "worse": avg("worse"),
        "losses": avg("accepted_worse"),
        "accept_pct": 100 * avg("accepted_worse") / avg("worse")
        if avg("worse")
        else "",
        "ties": avg("tied"),
        "invalid": avg("invalid"),
        "unchanged": avg("unchanged"),
        "improvements": avg("improved"),
        "record_step": avg("best_step"),
    }


def compare(rows, other):
    b = {(r["plan_seed"], r["seed"]): r for r in other}
    a = {(r["plan_seed"], r["seed"]) for r in rows}
    if not rows or len(a) != len(rows) or len(other) != len(b) or a != b.keys():
        raise ValueError("Brak pary")
    profiles = defaultdict(list)
    for r in rows:
        s = r["plan_seed"]
        ref = b[s, r["seed"]]
        if (r["initial"], r["dp"]) != (ref["initial"], ref["dp"]):
            raise ValueError("Inne wejście")
        profiles[s].append((int(r["best"]) - int(ref["best"])) / 100)
    diffs = [mean(g) for g in profiles.values()]
    # W walidacji losujemy całe pary ziaren wewnątrz jednego profilu.
    rng = random.Random(8011)
    boot = sorted(
        sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(5000)
    )
    scale = 10000 / int(rows[0]["dp"])
    return {
        "diff_pln": mean(diffs),
        "adv_pp": mean(diffs) * scale,
        "low_pp": boot[124] * scale,
        "high_pp": boot[4874] * scale,
        "wins": sum(x > 0 for x in diffs),
        "ties": diffs.count(0),
        "losses": sum(x < 0 for x in diffs),
    }


def combine(folder):
    raw, summary, pairs, axes = [], [], [], []
    for case in SIZES:
        trials = {}
        groups = defaultdict(list)
        for panel in PANELS:
            if case not in DETAILED and panel != "validation":
                continue
            configs, index = design(panel)
            for key, trial in configs.items():
                trials[panel, key] = trial
            for (factor, value), key in index.items():
                axes.append(
                    {
                        "case": case,
                        "panel": panel,
                        "factor": factor,
                        "value": value,
                        "run": key,
                    }
                )
            for i in PROFILES:
                part = read(folder / "parts" / f"{panel}-{case}-{i}.csv")
                plan, rs = seeds(panel, i)
                if any(
                    (r["case"], r["panel"], int(r["profile"])) != (case, panel, i)
                    for r in part
                ):
                    raise ValueError(f"Niewłaściwe dane dla {case}, {panel}, {i}")
                if len(part) != len(configs) * len(rs) or {
                    (r["run"], int(r["seed"]), int(r["plan_seed"])) for r in part
                } != {(k, z, plan) for k in configs for z in rs}:
                    raise ValueError((case, panel, i))
                raw.extend(part)
                for r in part:
                    groups[panel, r["run"]].append(r)
        for (panel, key), trial in trials.items():
            cfg = trial.config
            rows = groups[panel, key]
            summary.append(
                dict(
                    case=case,
                    panel=panel,
                    run=key,
                    method=trial.method,
                    mix=trial.mix,
                    weights=" ".join(str(int(v)) for v in cfg.weights),
                    steps=cfg.steps,
                    t0=cfg.initial_pln if trial.method in ("SA", "cold") else "",
                    tk=cfg.final_pln if trial.method in ("SA", "cold") else "",
                    level=cfg.per_level,
                    curve=cfg.cooling,
                    alpha=cfg.alpha,
                    last=cfg.temperature(cfg.steps - 1)
                    if trial.method in ("SA", "cold")
                    else "",
                    **summarize(rows),
                )
            )
            if trial.method != "SA":
                continue
            base = "sweep" if panel == "p0" else panel
            for (source, ref), control in trials.items():
                if (
                    source == base
                    and control.method != "SA"
                    and control.mix == trial.mix
                    and cfg.steps == control.config.steps
                ):
                    pairs.append(
                        dict(
                            case=case,
                            panel=panel,
                            run=key,
                            vs=control.method,
                            ref_panel=base,
                            ref_run=ref,
                            **compare(rows, groups[source, ref]),
                        )
                    )
    for name, data in [
        ("raw", raw),
        ("summary", summary),
        ("pairs", pairs),
        ("axes", axes),
    ]:
        write_csv(folder / (name + ".csv"), data)
        print(name, len(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/plain"))
    combine(parser.parse_args().out)
