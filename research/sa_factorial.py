"""Badanie parametrów SA na zamrożonych grafach. Zapis po każdym ziarnie."""

import argparse
import random
from collections import Counter
from pathlib import Path
from time import process_time

from samoloty_najw_zysk.annealing import anneal
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.models import Flight, FlightSchedule
from samoloty_najw_zysk.weights import OPERATORS

from .dense_model import dense_problem, direct_start, verify
from .random_profile import random_profile
from .sa_analysis import read
from .sa_grid import CASES, FULL, SEEDS, design
from .sa_study import write_csv


def greedy_dense(p, strategy):
    """construct_greedy na pełnym grafie metrycznym. Najszybszy powrót jest bezpośredni."""
    a, ready, score, high = p.hub, 0, 0, 0
    visited = {a}
    prefix = []
    best = FlightSchedule()
    turn = p.parameters.turnaround_slots
    while ready < p.parameters.horizon_slots:
        choice = None
        for route in p.outgoing[a]:
            b = route.destination
            if b in visited:
                continue
            t = ready + route.duration_slots + turn
            if t + p.routes[b, p.hub].duration_slots > p.parameters.horizon_slots:
                continue
            gain = p.market[a, b].profit_grosz[ready]
            rank = (
                route.distance_km
                if strategy == "farthest"
                else gain / route.variable_cost_grosz
            )
            option = rank, gain, b, t
            if choice is None or option > choice:
                choice = option
        if choice is None:
            break
        _, gain, b, t = choice
        prefix.append(Flight(a, b, ready))
        a, ready = b, t
        visited.add(a)
        score += gain
        value = score + p.market[a, p.hub].profit_grosz[t]
        if value > high:
            best = FlightSchedule((*prefix, Flight(a, p.hub, t)))
            high = value
    verify(p, best, high)
    return best


def measure(p, s, trial, seed, dp):
    cfg = trial.config
    start = schedule_profit_grosz(p, s)
    tick = process_time()
    r = anneal(p, s, cfg, seed, record=True)
    cpu = process_time() - tick
    value = r.operating_profit_grosz
    verify(p, r.schedule, value)
    if not max(start, 0) <= value <= dp:
        raise ValueError((trial, seed, value))
    counts = Counter(x.operator for x in r.trace[1:])
    if sum(counts.values()) != cfg.steps or any(
        counts[m] and not w for m, w in zip(OPERATORS, cfg.weights)
    ):
        raise ValueError("Niedozwolony ruch")
    return dict(
        label=trial.label,
        seed=seed,
        initial_grosz=start,
        dp_grosz=dp,
        best_grosz=value,
        final_grosz=r.final_grosz,
        gap=round(100 * (dp - value) / dp, 9),
        start_flights=len(s),
        flights=len(r.schedule),
        best_step=r.best_step,
        invalid=r.invalid,
        unchanged=r.unchanged,
        improved=r.improved,
        tied=r.tied,
        worse=r.worse,
        accepted=r.accepted_worse,
        cpu_ms=round(cpu * 1000, 4),
        **{m: counts[m] for m in OPERATORS},
    )


def study(folder, case, seeds):
    trials, _ = design(case)
    p, _ = dense_problem(*map(int, case.split("x")))
    info = next(
        r
        for r in read(Path(__file__).with_name("dense") / "info.csv")
        if r["case"] == case
    )
    dp = int(info["dp_grosz"])
    starts = {"profit_time": direct_start(p), "empty": FlightSchedule()}
    if schedule_profit_grosz(p, starts["profit_time"]) != int(info["start_grosz"]):
        raise ValueError("Inny start")
    if case in FULL:
        for name in ("farthest", "profit_cost"):
            starts[name] = greedy_dense(p, name)
    for seed in seeds:
        starts["random"] = random_profile(p, 100000 + seed)
        verify(p, starts["random"], schedule_profit_grosz(p, starts["random"]))
        tasks = list(trials)
        random.Random(seed + 776).shuffle(tasks)
        rows = [measure(p, starts[t.start], t, seed, dp) for t in tasks]
        write_csv(folder / f"{case}-{seed}.csv", rows)
        print(case, seed, len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    parser.add_argument("--seeds", nargs="+", type=int, choices=SEEDS, default=SEEDS)
    parser.add_argument("--out", type=Path, default=Path("results/sa_grid/parts"))
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for case in args.cases:
        study(args.out, case, args.seeds)
