"""Badanie skali na pełnych grafach. Zobacz docs/SIEC_GESTA.md."""

import argparse
import json
import platform
import random
from dataclasses import replace
from itertools import groupby
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np

from samoloty_najw_zysk.annealing import SAConfig, anneal
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.models import FlightSchedule
from samoloty_najw_zysk.search import improve

from .dense_model import dense_problem, direct_start, solve_dense, verify
from .dense_snapshot import SIZES
from .sa_analysis import read
from .sa_study import summary, write_csv

VARIANTS = {
    "LS": None,
    "SA500": SAConfig(initial_pln=500),
    "geo": SAConfig(),
    "linear": SAConfig(cooling="linear"),
    "reciprocal": SAConfig(cooling="reciprocal"),
}
SEEDS = range(30, 60)
DAYS = (1, 7, 30)


def bench(n, days, out, budget=1200):
    case = f"{n}x{days}"
    out.mkdir(parents=True, exist_ok=True)
    t0 = perf_counter()
    p, travel = dense_problem(n, days)
    t1 = perf_counter()
    dp = solve_dense(p, travel)
    t2 = perf_counter()
    warm = direct_start(p)
    t3 = perf_counter()
    optimum = dp.operating_profit_grosz
    print(case, "DP", optimum / 100, "PLN", round(t2 - t1, 3), "s", flush=True)
    raw, plans, tables = [], [], []

    def plan_rows(name, variant, seed, plan):
        for i, f in enumerate(plan.flights, 1):
            a, b, t = f.origin, f.destination, f.departure_slot
            plans.append(
                dict(
                    case=case,
                    start=name,
                    variant=variant,
                    seed=seed,
                    leg=i,
                    origin=a,
                    destination=b,
                    departure=t,
                    arrival=t + p.routes[a, b].duration_slots,
                    profit_grosz=p.market[a, b].profit_grosz[t],
                )
            )

    plan_rows("", "DP", "", dp.schedule)
    plan_rows("profit_time", "start", "", warm)
    start_profit = schedule_profit_grosz(p, warm)
    info = dict(
        case=case,
        airports=n,
        days=days,
        slots=96 * days,
        routes=len(p.routes),
        states=p.live_aircraft_states,
        max_km=round(max(r.distance_km for r in p.routes.values()), 4),
        periods=len(p.market.payoffs),
        build_ms=round((t1 - t0) * 1000, 4),
        dp_ms=round((t2 - t1) * 1000, 4),
        start_ms=round((t3 - t2) * 1000, 4),
        dp_grosz=optimum,
        dp_flights=len(dp.schedule),
        start_grosz=start_profit,
        start_flights=len(warm),
    )
    starts = {"profit_time": warm}
    if days == 1:
        starts["empty"] = FlightSchedule()
    for name, start in starts.items():
        initial = schedule_profit_grosz(p, start)
        for variant, cfg in VARIANTS.items():
            if cfg is not None:
                cfg = replace(cfg, steps=budget)
            group = []
            for seed in SEEDS:
                tick = perf_counter()
                if cfg is None:
                    result = improve(
                        p, start, name, budget // 10, 10, random.Random(seed)
                    )
                else:
                    result = anneal(p, start, cfg, seed)
                elapsed = 1000 * (perf_counter() - tick)
                value = result.operating_profit_grosz
                verify(p, result.schedule, value)
                if not initial <= value <= optimum:
                    raise ValueError(f"Wynik poza granicami {case} {seed}")
                if (
                    cfg
                    and sum(
                        getattr(result, k)
                        for k in ("invalid", "unchanged", "improved", "tied", "worse")
                    )
                    != cfg.steps
                ):
                    raise ValueError("Błąd budżetu")
                if seed == SEEDS.start:
                    plan_rows(name, variant, seed, result.schedule)
                group.append(
                    dict(
                        case=case,
                        start=name,
                        variant=variant,
                        method="ls" if cfg is None else "sa",
                        seed=seed,
                        attempts=budget,
                        t0=cfg.initial_pln if cfg else "",
                        tk=cfg.final_pln if cfg else "",
                        cooling=cfg.cooling if cfg else "",
                        level=cfg.per_level if cfg else "",
                        dp_grosz=optimum,
                        initial_grosz=initial,
                        profit_grosz=value,
                        profit_pln=value / 100,
                        gap_pct=round(100 * (optimum - value) / optimum, 9),
                        flights=len(result.schedule),
                        ms=round(elapsed, 4),
                        final_grosz=getattr(result, "final_grosz", value),
                        **{
                            k: getattr(result, k, 0)
                            for k in (
                                "invalid",
                                "unchanged",
                                "improved",
                                "tied",
                                "worse",
                                "accepted_worse",
                                "best_step",
                            )
                        },
                    )
                )
            raw.extend(group)
            agg = summary(group)
            tables.append(
                dict(
                    start=name,
                    **agg,
                    median_flights=median(r["flights"] for r in group),
                    better_than_start=sum(r["profit_grosz"] > initial for r in group),
                )
            )
            print(case, name, variant, agg["median_gap"], agg["median_ms"], flush=True)
    for kind, rows in [
        ("raw", raw),
        ("plans", plans),
        ("summary", tables),
        ("info", [info]),
    ]:
        write_csv(out / f"{kind}-{case}.csv", rows)


def combine(folder):
    for kind in ("info", "raw", "plans", "summary"):
        rows = [
            r
            for n in SIZES
            for days in DAYS
            for r in read(folder / f"{kind}-{n}x{days}.csv")
        ]
        write_csv(folder.parent / f"{kind}.csv", rows)
    raw = read(folder.parent / "raw.csv")
    pairs = []
    for (case, start), group in groupby(raw, key=lambda r: (r["case"], r["start"])):
        batch = list(group)
        ls = {r["seed"]: int(r["profit_grosz"]) for r in batch if r["variant"] == "LS"}
        for label in list(VARIANTS)[1:]:
            delta = [
                int(r["profit_grosz"]) - ls[r["seed"]]
                for r in batch
                if r["variant"] == label
            ]
            if len(delta) != len(SEEDS):
                raise ValueError("Brak wyników")
            pairs.append(
                dict(
                    case=case,
                    start=start,
                    variant=label,
                    wins=sum(v > 0 for v in delta),
                    ties=delta.count(0),
                    losses=sum(v < 0 for v in delta),
                    mean_advantage_pln=round(sum(delta) / (100 * len(delta)), 2),
                )
            )
    write_csv(folder.parent / "pairs.csv", pairs)
    metadata = dict(
        python=platform.python_version(),
        platform=platform.system(),
        numpy=np.__version__,
        seeds=list(SEEDS),
        sizes=SIZES,
        days=DAYS,
        attempts=1200,
        ls_iterations=120,
        ls_samples=10,
        extra=dict(case="1000x30", attempts=4800, ls_iterations=480),
    )
    (folder.parent / "run.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/dense"))
    parser.add_argument("--sizes", type=int, nargs="+", choices=SIZES, default=SIZES)
    parser.add_argument("--days", type=int, nargs="+", choices=DAYS, default=DAYS)
    parser.add_argument("--combine-only", action="store_true")
    parser.add_argument("--extra-only", action="store_true")
    args = parser.parse_args()
    folder = args.out / "parts"
    if not args.combine_only and not args.extra_only:
        for size in args.sizes:
            for days in args.days:
                bench(size, days, folder)
    complete = tuple(args.sizes) == SIZES and tuple(args.days) == DAYS
    if args.extra_only or (complete and not args.combine_only):
        bench(1000, 30, args.out / "extra", 4800)
    if not args.extra_only and (args.combine_only or complete):
        combine(folder)
