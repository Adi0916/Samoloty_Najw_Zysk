"""Kontrolowany przykład z jedną barierą zysku. Wszystkie kwoty są sztuczne."""

import argparse
from pathlib import Path

from samoloty_najw_zysk.annealing import SAConfig, anneal
from samoloty_najw_zysk.exact import solve_exact
from samoloty_najw_zysk.models import (
    Airport,
    Flight,
    FlightSchedule,
    MarketData,
    Parameters,
    Problem,
    Route,
)

from .sa_study import write_csv


def barrier():
    airports = {a: Airport(a, a, "medium_airport", 0, i) for i, a in enumerate("HABXY")}
    rewards = {"HA": 40, "AB": 30, "BH": 30, "HX": 30, "XB": 30, "XY": 70, "YH": 60}
    routes = {(a, b): Route(a, b, 100, 1, 0, 0) for a, b in rewards}
    outgoing = {a: tuple(r for r in routes.values() if r.origin == a) for a in airports}
    market = {
        (a, b): MarketData((1,) * 19, (z * 100,) * 19, (z * 100,) * 19)
        for (a, b), z in rewards.items()
    }
    p = Problem(
        "H", airports, routes, market, outgoing, parameters=Parameters(horizon_slots=19)
    )
    start = FlightSchedule(
        (Flight("H", "A", 0), Flight("A", "B", 9), Flight("B", "H", 18))
    )
    return p, start


def run():
    problem, start = barrier()
    optimum = solve_exact(problem).operating_profit_grosz
    rows = []
    for t in (0.00001, 1, 10, 30, 100):
        cfg = SAConfig(steps=120, initial_pln=t, final_pln=min(t, 0.1))
        for seed in range(100):
            result = anneal(problem, start, cfg, seed, moves="replace", record=True)
            z = result.operating_profit_grosz
            first = next(
                (s for s in result.trace if s.decision == "accept_worse"), None
            )
            if z > optimum or (
                z > 10000 and (not first or first.current_grosz != 9000)
            ):
                raise ValueError("Niespójna ścieżka")
            rows.append(
                {
                    "t0": t,
                    "seed": seed,
                    "profit_grosz": z,
                    "hit": int(z == optimum),
                    "accepted": result.accepted_worse,
                    "best_step": result.best_step,
                    "first_loss": first.step if first else 0,
                }
            )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/moves"))
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    write_csv(args.out / "barrier.csv", run())
