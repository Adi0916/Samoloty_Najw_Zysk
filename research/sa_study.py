"""Powtarzalne porównania SA na modelu z mastera. Uruchom jako python -m research.sa_study."""

import argparse
import csv
import json
import platform
import random
import statistics as stats
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from samoloty_najw_zysk.annealing import STARTS, SAConfig, anneal, initial_schedule
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.data_loader import build_problem
from samoloty_najw_zysk.exact import solve_exact
from samoloty_najw_zysk.models import Parameters
from samoloty_najw_zysk.search import improve, optimize
from samoloty_najw_zysk.validation import validate_schedule

from . import ROOT

DATA = ROOT / "research" / "sa" / "airports.csv"
BUDGET = 1200


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def problem_for(n, days):
    """Przekaż niezmienionemu loaderowi dokładnie po jednym stanie na zliczoną maszynę."""
    with DATA.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))[:n]
    if len(rows) != n or n < 2 or days < 1:
        raise ValueError("Sprawdź rozmiar i liczbę dni.")
    states = [
        [None] * 5 + [float(r["longitude"]), float(r["latitude"]), None, True]
        for r in rows
        for _ in range(int(r["ground_count"]))
    ]
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "lotniska.csv"
        write_csv(path, rows)
        return build_problem(
            path, parameters=Parameters(horizon_slots=96 * days), aircraft_states=states
        )


def settings():
    """Jeden zmieniany czynnik. Dwa dodatkowe przekroje chłodzenia dla wysokiego T0."""
    ref = SAConfig()
    grid = {"base": ("profit_time", ref)}
    for field, values in {
        "initial_pln": (500, 2000, 50000, 200000, 1000000),
        "final_pln": (1, 10, 1000, 5000),
        "per_level": (1, 5, 50, 100),
        "alpha": (0.90, 0.95, 0.98, 0.995, 1.0),
        "steps": (300, 600, 2400, 4800),
        "cooling": ("linear", "reciprocal"),
    }.items():
        for value in values:
            grid[f"{field}={value}"] = ("profit_time", replace(ref, **{field: value}))
    for start in STARTS[:-1]:
        grid["start=" + start] = (start, ref)
    for curve in ("linear", "reciprocal"):
        grid[f"hot-{curve}"] = (
            "profit_time",
            replace(ref, initial_pln=200000, cooling=curve),
        )
    return grid


def ls(problem, starts, seed):
    """Te same pętle i kolejność losowania co w search.optimize, ze wspólnymi startami."""
    rng = random.Random(seed)
    return max(
        (
            improve(problem, s, name, BUDGET // (10 * len(starts)), 10, rng)
            for name, s in starts.items()
        ),
        key=lambda obj: obj.operating_profit_grosz,
    )


def summary(group):
    scores = [r["profit_pln"] for r in group]
    pct = [r["gap_pct"] for r in group]
    worse = sum(r["worse"] for r in group)
    total = sum(r["attempts"] for r in group)
    return dict(
        case=group[0]["case"],
        variant=group[0]["variant"],
        n=len(group),
        mean_pln=round(stats.mean(scores), 2),
        median_pln=round(stats.median(scores), 3),
        min_pln=min(scores),
        max_pln=max(scores),
        sd_pln=round(stats.stdev(scores), 2) if len(scores) > 1 else 0,
        median_gap=round(stats.median(pct), 6),
        mean_gap=round(stats.mean(pct), 6),
        optima=sum(r["profit_grosz"] == r["dp_grosz"] for r in group),
        median_ms=round(stats.median(r["ms"] for r in group), 4),
        no_change_pct=round(
            100 * sum(r["unchanged"] + r["invalid"] for r in group) / total, 4
        )
        if group[0]["method"] == "sa"
        else "",
        accept_worse_pct=round(100 * sum(r["accepted_worse"] for r in group) / worse, 4)
        if worse
        else "",
        mean_best_step=round(stats.mean(r["best_step"] for r in group), 1)
        if group[0]["method"] == "sa"
        else "",
    )


def run_case(out, n, days, variants, seeds, empty_only=False):
    key = f"{n}x{days}"
    print(key, "…", flush=True)
    t = perf_counter()
    p = problem_for(n, days)
    build_ms = 1000 * (perf_counter() - t)
    t = perf_counter()
    dp = solve_exact(p)
    dp_ms = 1000 * (perf_counter() - t)
    optimum = dp.operating_profit_grosz
    starts = {}
    costs = []
    for name in ("empty",) if empty_only else STARTS:
        t = perf_counter()
        starts[name] = initial_schedule(p, name)
        costs.append(
            dict(
                start=name,
                ms=round(1000 * (perf_counter() - t), 4),
                flights=len(starts[name]),
                profit_pln=schedule_profit_grosz(p, starts[name]) / 100,
            )
        )
    write_csv(out / f"starts-{key}.csv", costs)
    raw, plans, curves = [], [], []

    def add(variant, method, result, seed, elapsed, start="", cfg=None):
        value = result.operating_profit_grosz
        if (
            validate_schedule(result.schedule, p)
            or schedule_profit_grosz(p, result.schedule) != value
            or not 0 <= value <= optimum
        ):
            raise RuntimeError(f"Błąd weryfikacji {key} {variant} {seed}")
        raw.append(
            dict(
                case=key,
                variant=variant,
                method=method,
                seed=seed,
                start=start,
                attempts=cfg.steps if cfg else (BUDGET if method == "ls" else 0),
                t0=cfg.initial_pln if cfg else "",
                end=cfg.final_pln if cfg else "",
                cooling=cfg.cooling if cfg else "",
                alpha=cfg.alpha if cfg else "",
                level=cfg.per_level if cfg else "",
                last_temp=cfg.temperature(cfg.steps - 1) if cfg else "",
                dp_grosz=optimum,
                profit_grosz=value,
                profit_pln=value / 100,
                gap_pct=round(100 * (optimum - value) / optimum, 9) if optimum else 0,
                flights=len(result.schedule),
                ms=round(elapsed, 4),
                final_grosz=result.final_grosz if cfg else value,
                **{
                    name: getattr(result, name, 0)
                    for name in (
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
        if seed == seeds.start or method == "dp":
            for i, f in enumerate(result.schedule.flights, 1):
                route = p.routes[f.origin, f.destination]
                market = p.market[f.origin, f.destination]
                h = f.departure_slot
                plans.append(
                    dict(
                        variant=variant,
                        seed=seed,
                        index=i,
                        origin=f.origin,
                        destination=f.destination,
                        departure=h,
                        arrival=h + route.duration_slots,
                        demand=market.demand[h],
                        served=min(p.parameters.aircraft_capacity, market.demand[h]),
                        price_grosz=market.ticket_price_grosz[h],
                        cost_grosz=route.variable_cost_grosz,
                        profit_grosz=market.profit_grosz[h],
                    )
                )

    add("DP", "dp", dp, "", dp_ms)
    for seed in seeds:
        t = perf_counter()
        result = ls(p, starts, seed)
        add("LS", "ls", result, seed, 1000 * (perf_counter() - t), result.start_name)
        if seed == seeds.start and not empty_only:
            if result != optimize(p, BUDGET // 40, 10, seed):
                raise RuntimeError("Rozbieżność z search.optimize z mastera.")
    for label, (start, cfg) in variants.items():
        print(key, label, flush=True)
        for seed in seeds:
            t = perf_counter()
            result = anneal(p, starts[start], cfg, seed)
            add(label, "sa", result, seed, 1000 * (perf_counter() - t), start, cfg)
            if (
                result.invalid
                + result.unchanged
                + result.improved
                + result.tied
                + result.worse
                != cfg.steps
            ):
                raise RuntimeError("Licznik prób")
            if seed == seeds.start:
                replay = anneal(p, starts[start], cfg, seed, record=True)
                if replace(replay, trace=()) != result:
                    raise RuntimeError("Zmiana wyniku przy rejestrowaniu śladu")
                if label in (
                    "base",
                    "selected",
                    "initial_pln=200000",
                    "cooling=linear",
                    "cooling=reciprocal",
                ):
                    write_csv(
                        out / f"trace-{key}-{label}.csv",
                        [asdict(step) for step in replay.trace],
                    )
                for step in replay.trace:
                    if step.step % max(1, cfg.steps // 100) == 0:
                        curves.append(
                            dict(
                                variant=label,
                                step=step.step,
                                temperature=step.temperature_pln,
                                current_pln=step.current_grosz / 100,
                                best_pln=step.best_grosz / 100,
                            )
                        )
    table = [
        summary([r for r in raw if r["variant"] == label])
        for label in ("DP", "LS", *variants)
    ]
    for name, data in (
        ("raw", raw),
        ("summary", table),
        ("plans", plans),
        ("curves", curves),
    ):
        write_csv(out / f"{name}-{key}.csv", data)
    return dict(
        n=n,
        days=days,
        routes=len(p.routes),
        states=p.live_aircraft_states,
        build_ms=round(build_ms, 4),
        first_seed=seeds.start,
    ), table


def study(out, repeats=30):
    if repeats < 1:
        raise ValueError("Wymagane co najmniej jedno powtórzenie.")
    out.mkdir(parents=True, exist_ok=True)
    grid = settings()
    case, table = run_case(out, 5, 7, grid, range(repeats))
    # Ustalony z góry wybór przy identycznym budżecie 1200 prób.
    eligible = [
        r
        for r in table
        if r["variant"] in grid and grid[r["variant"]][1].steps == BUDGET
    ]
    winner = min(
        eligible, key=lambda r: (r["median_gap"], r["mean_gap"], r["variant"])
    )["variant"]
    print("Wybrano", winner, flush=True)
    compare = {
        "base": grid["base"],
        "linear": grid["cooling=linear"],
        "reciprocal": grid["cooling=reciprocal"],
    }
    if grid[winner] not in compare.values():
        compare["selected"] = grid[winner]
    cases = [case]
    for n, days in ((3, 1), (10, 30), (100, 1)):
        settings_for_case = compare
        if n == 100:
            settings_for_case = {
                key: ("empty", cfg) for key, (_, cfg) in compare.items()
            }
            if len(set(settings_for_case.values())) != len(settings_for_case):
                settings_for_case.pop("selected")
        entry, _ = run_case(
            out, n, days, settings_for_case, range(repeats, 2 * repeats), n == 100
        )
        cases.append(entry)
    meta = dict(
        python=platform.python_version(),
        platform=platform.system(),
        repeats=repeats,
        selected=winner,
        selected_start=grid[winner][0],
        selected_config=asdict(grid[winner][1]),
        cases=cases,
    )
    (out / "study.json").write_text(json.dumps(meta, indent=2), "utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/sa"))
    parser.add_argument("--repeats", type=int, default=30)
    args = parser.parse_args()
    study(args.out, args.repeats)
