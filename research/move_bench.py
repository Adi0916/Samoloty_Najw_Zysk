"""Badanie sąsiedztw na zamrożonym rynku. Wykorzystuje dokładne punkty odniesienia z dense_bench."""

import argparse
import random
from pathlib import Path
from statistics import mean, median, stdev
from time import perf_counter

from samoloty_najw_zysk.annealing import SAConfig, anneal
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.neighborhoods import MODES
from samoloty_najw_zysk.search import improve

from .dense_model import dense_problem, direct_start, verify
from .sa_analysis import read
from .sa_study import write_csv

CASES = ("100x1", "200x7", "100x30", "200x30", "500x30", "1000x30")
SEEDS = range(30, 60)
BASE = Path(__file__).with_name("dense")
SOLVERS = ("LS", "SA500")


def execute(p, start, method, mode, seed, attempts=1200, record=False, *, start_name="profit_time"):
    if method == "LS":
        return improve(
            p, start, start_name, attempts // 10, 10, random.Random(seed), moves=mode
        )
    return anneal(
        p,
        start,
        SAConfig(initial_pln=500, steps=attempts),
        seed,
        record=record,
        moves=mode,
    )


def aggregate(raw):
    results = []
    for method in SOLVERS:
        base = {
            int(r["seed"]): int(r["profit_grosz"])
            for r in raw
            if r["method"] == method and r["mode"] == "classic"
        }
        for mode in MODES:
            group = [r for r in raw if r["method"] == method and r["mode"] == mode]
            if not group:
                continue
            profits = [int(r["profit_grosz"]) / 100 for r in group]
            diffs = [
                (int(r["profit_grosz"]) - base[int(r["seed"])]) / 100 for r in group
            ]
            results.append(
                dict(
                    case=group[0]["case"],
                    method=method,
                    mode=mode,
                    attempts=group[0]["attempts"],
                    n=len(group),
                    median_pln=round(median(profits), 3),
                    mean_pln=round(mean(profits), 2),
                    sd_pln=round(stdev(profits), 2),
                    min_pln=min(profits),
                    max_pln=max(profits),
                    median_gap=round(median(float(r["gap_pct"]) for r in group), 6),
                    median_ms=round(median(float(r["ms"]) for r in group), 4),
                    wins=sum(v > 0 for v in diffs),
                    ties=diffs.count(0),
                    losses=sum(v < 0 for v in diffs),
                    mean_gain_pln=round(mean(diffs), 2),
                    optima=sum(
                        int(r["profit_grosz"]) == int(r["dp_grosz"]) for r in group
                    ),
                )
            )
    return results


def run(case, folder, scaled=False):
    n, days = map(int, case.split("x"))
    p, _ = dense_problem(n, days)
    s = direct_start(p)
    info = next(r for r in read(BASE / "info.csv") if r["case"] == case)
    optimum = int(info["dp_grosz"])
    initial = schedule_profit_grosz(p, s)
    if initial != int(info["start_grosz"]):
        raise ValueError("Inny plan startowy")
    historical = {
        (r["variant"], int(r["seed"])): int(r["profit_grosz"])
        for r in read(BASE / "raw.csv")
        if r["case"] == case and r["start"] == "profit_time"
    }
    folder.mkdir(exist_ok=True, parents=True)
    tag = "scaled" if scaled else "raw"
    counts = {(method, mode): 1200 for method in SOLVERS for mode in MODES}
    if scaled:
        results = aggregate(read(folder / f"raw-{case}.csv"))
        times = {(r["method"], r["mode"]): r["median_ms"] for r in results}
        for method, mode in counts:
            counts[method, mode] = max(
                10, round(120 * times[method, "classic"] / times[method, mode]) * 10
            )
    raw, plans, curves = [], [], []
    for seed in SEEDS:
        # Zmienna kolejność wariantów ogranicza wpływ rozgrzania i obciążenia systemu.
        tasks = list(counts)
        random.Random(seed + 119).shuffle(tasks)
        for method, mode in tasks:
            attempts = counts[method, mode]
            tick = perf_counter()
            result = execute(p, s, method, mode, seed, attempts)
            elapsed = 1000 * (perf_counter() - tick)
            z = result.operating_profit_grosz
            verify(p, result.schedule, z)
            if not initial <= z <= optimum or (
                mode == "classic" and z != historical[method, seed]
            ):
                raise ValueError(f"Niezgodny wynik {case} {seed} {method} {mode}")
            raw.append(
                dict(
                    case=case,
                    method=method,
                    mode=mode,
                    seed=seed,
                    attempts=attempts,
                    dp_grosz=optimum,
                    initial_grosz=initial,
                    profit_grosz=z,
                    gap_pct=round(100 * (optimum - z) / optimum, 9),
                    ms=round(elapsed, 4),
                    flights=len(result.schedule),
                    improved=getattr(result, "improved", ""),
                    accepted_worse=getattr(result, "accepted_worse", ""),
                    invalid=getattr(result, "invalid", ""),
                    unchanged=getattr(result, "unchanged", ""),
                )
            )
            if seed == SEEDS.start and not scaled:
                if method == "LS":
                    progress = [
                        (i * 10, value, value)
                        for i, value in enumerate(result.history_grosz)
                    ]
                else:
                    replay = execute(p, s, method, mode, seed, attempts, True)
                    if replay.schedule != result.schedule:
                        raise ValueError("Rejestrowanie zmieniło plan")
                    progress = [
                        (r.step, r.current_grosz, r.best_grosz)
                        for r in replay.trace
                        if r.step % 10 == 0
                    ]
                for step, current, best in progress:
                    curves.append(
                        dict(
                            case=case,
                            method=method,
                            mode=mode,
                            seed=seed,
                            attempts=step,
                            current_grosz=current,
                            best_grosz=best,
                        )
                    )
                for i, f in enumerate(result.schedule.flights, 1):
                    a, b, t = f.origin, f.destination, f.departure_slot
                    plans.append(
                        dict(
                            case=case,
                            method=method,
                            mode=mode,
                            seed=seed,
                            index=i,
                            origin=a,
                            destination=b,
                            departure=t,
                            arrival=t + p.routes[a, b].duration_slots,
                            profit_grosz=p.market[a, b].profit_grosz[t],
                        )
                    )
        if (seed + 1) % 5 == 0:
            print(case, tag, seed + 1 - SEEDS.start, flush=True)
    raw.sort(key=lambda r: (r["method"], r["mode"], r["seed"]))
    if not scaled:
        write_csv(folder / f"plans-{case}.csv", plans)
        write_csv(folder / f"curves-{case}.csv", curves)
    write_csv(folder / f"{tag}-{case}.csv", raw)
    for r in aggregate(raw):
        print(
            case,
            tag,
            r["method"],
            r["mode"],
            r["median_gap"],
            r["median_ms"],
            flush=True,
        )


def combine(out):
    for tag in ("raw", "curves", "plans", "scaled"):
        cases = ("100x1", "1000x30") if tag == "scaled" else CASES
        data = [r for case in cases for r in read(out / "parts" / f"{tag}-{case}.csv")]
        write_csv(out / f"{tag}.csv", data)
        if tag in ("raw", "scaled"):
            groups = [
                g
                for case in cases
                for g in aggregate([r for r in data if r["case"] == case])
            ]
            write_csv(out / f"{tag}-summary.csv", groups)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/moves"))
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    parser.add_argument("--combine-only", action="store_true")
    args = parser.parse_args()
    if not args.combine_only:
        for case in args.cases:
            run(case, args.out / "parts")
            if case in ("100x1", "1000x30"):
                run(case, args.out / "parts", scaled=True)
    if args.combine_only or tuple(args.cases) == CASES:
        combine(args.out)
