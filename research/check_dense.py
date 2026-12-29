"""Weryfikacja badań dużych grafów z implementacją referencyjną. Wymaga NumPy."""

import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np

from samoloty_najw_zysk.annealing import anneal
from samoloty_najw_zysk.calculations import market_multiplier
from samoloty_najw_zysk.exact import solve_exact
from samoloty_najw_zysk.initial import construct_profit_time
from samoloty_najw_zysk.models import FlightSchedule

from .dense_bench import VARIANTS
from .dense_model import Market, dense_problem, direct_start, solve_dense
from .sa_analysis import read
from .sa_study import problem_for, write_csv


def check_model(out):
    checks = []

    def check(name, passed, details):
        if not passed:
            raise AssertionError(f"{name}: {details}")
        checks.append({"check": name, "result": "OK", "details": details})
        print(name, details, flush=True)

    for n, days in ((3, 1), (5, 7), (10, 30)):
        p = problem_for(n, days)
        codes = sorted(p.airports)
        travel = np.zeros((n, n), dtype=np.int32)
        h = p.parameters.horizon_slots
        gains = np.zeros((h, n, n), dtype=np.int64)
        for i, a in enumerate(codes):
            for j, b in enumerate(codes):
                if a != b:
                    travel[i, j] = p.routes[a, b].duration_slots
                    gains[:, i, j] = p.market[a, b].profit_grosz
        multipliers = [market_multiplier(t) for t in range(h)]
        distinct = sorted(set(multipliers))
        periods = tuple(distinct.index(m) for m in multipliers)
        compact = gains[[multipliers.index(m) for m in distinct]]
        small = replace(
            p,
            airports={k: p.airports[k] for k in codes},
            market=Market(codes, compact, periods),
        )
        check("dp-small", solve_exact(p) == solve_dense(small, travel), f"{n}x{days}")
        check(
            "profit-time",
            construct_profit_time(p) == direct_start(small),
            f"{n}x{days}",
        )
    p0 = problem_for(100, 1)
    p, t = dense_problem(100, 1)
    check("routes", p.routes == p0.routes and p.outgoing == p0.outgoing, "9900")
    check(
        "market",
        all(
            p.market[k].profit_grosz[i] == g
            for k, v in p0.market.items()
            for i, g in enumerate(v.profit_grosz)
        ),
        "950400",
    )
    check("dp-100x1", solve_exact(p0) == solve_dense(p, t), "100x1")
    for variant, config in VARIANTS.items():
        if config is not None:
            check(
                "anneal-identical",
                anneal(p0, FlightSchedule(), config, 30, record=True)
                == anneal(p, FlightSchedule(), config, 30, record=True),
                variant,
            )
    for n, days in ((100, 7), (200, 1), (100, 30)):
        p, t = dense_problem(n, days)
        check("dp-compact", solve_dense(p, t) == solve_exact(p), f"{n}x{days}")
    # Weryfikacja każdego kierunku i każdej odrębnej kombinacji dnia i godziny.
    p, t = dense_problem(1000, 30)
    factors = sorted({market_multiplier(i) for i in range(p.parameters.horizon_slots)})
    checked = 0
    for r in p.routes.values():
        i, j = p.market.lookup[r.origin], p.market.lookup[r.destination]
        base = 220 + 0.42 * round(r.distance_km, 2)
        demand = 95 + min(60, r.airport_activity)
        for k, m in enumerate(factors):
            price = round(base * (0.85 + 0.20 * m) * 100)
            profit = (
                min(p.parameters.aircraft_capacity, round(demand * m)) * price
                - r.variable_cost_grosz
            )
            if profit != p.market.payoffs[k, i, j]:
                raise ValueError(f"Niezgodność zysku {r.origin}-{r.destination}, m={m}")
            checked += 1
    check("market-1000x30", checked == 7_992_000, str(checked))
    previous = read(Path(__file__).with_name("sa") / "raw-100x1.csv")
    original = {
        (r["variant"], r["seed"]): r["profit_grosz"]
        for r in previous
        if r["method"] != "dp"
    }
    labels = {"geo": "base", "SA500": "selected"}
    new = {
        (labels.get(r["variant"], r["variant"]), r["seed"]): r["profit_grosz"]
        for r in read(out / "raw.csv")
        if r["case"] == "100x1" and r["start"] == "empty"
    }
    check("replay", len(original) == 150 and original == new, "150")
    write_csv(out / "checks.csv", checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/dense"))
    check_model(parser.parse_args().out)
