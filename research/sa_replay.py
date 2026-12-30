"""Odtwarza decyzje w mieszance i wyszukuje przykłady rzeczywistych ruchów."""

import argparse
import random
from collections import Counter
from dataclasses import asdict, replace
from pathlib import Path

from samoloty_najw_zysk.annealing import anneal
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.models import FlightSchedule
from samoloty_najw_zysk.validation import validate_schedule
from samoloty_najw_zysk.weights import OPERATORS, weighted_proposal

from .dense_model import dense_problem, direct_start
from .random_profile import random_profile
from .sa_grid import FULL, REF, SEEDS, SINGLES
from .sa_study import write_csv


def showcase(p):
    rows = []
    s = random_profile(p, 100060)
    old = schedule_profit_grosz(p, s)
    for move in OPERATORS:
        rng = random.Random(901)
        for attempt in range(1, 10001):
            _, candidate = weighted_proposal(p, s, rng, SINGLES[move])
            if candidate is None or s == candidate:
                continue
            if errors := validate_schedule(candidate, p):
                raise ValueError(errors)
            i = 0
            j = 0
            a, b = s.flights, candidate.flights
            while i < min(len(a), len(b)) and a[i] == b[i]:
                i += 1
            while j < min(len(a), len(b)) - i and a[-j - 1] == b[-j - 1]:
                j += 1
            left, right = a[i : len(a) - j], b[i : len(b) - j]
            if max(len(left), len(right)) > 4 or min(len(left), len(right)) == 0:
                continue
            if move == "window" and len(left) == len(right):
                continue
            if move == "retime" and len(left) < 2:
                continue
            if move == "remove" and len(left) < 2:
                continue
            if move == "shift" and len(left) > 1:
                continue
            new = schedule_profit_grosz(p, candidate)
            if (
                schedule_profit_grosz(p, FlightSchedule(right))
                - schedule_profit_grosz(p, FlightSchedule(left))
                != new - old
            ):
                raise ValueError("Zmiana poza fragmentem")
            for phase, block in [("before", left), ("after", right)]:
                for k, f in enumerate(block):
                    route = p.routes[f.origin, f.destination]
                    rows.append(
                        {
                            "operator": move,
                            "attempt": attempt,
                            "phase": phase,
                            "index": i + k + 1,
                            "origin": f.origin,
                            "destination": f.destination,
                            "departure": f.departure_slot,
                            "arrival": f.departure_slot + route.duration_slots,
                            "delta_grosz": new - old,
                            "profit_grosz": p.market[
                                f.origin, f.destination
                            ].profit_grosz[f.departure_slot],
                        }
                    )
            break
        else:
            raise ValueError(move)
    return rows


def replay(out):
    stats, history = [], []
    for case in FULL:
        p, _ = dense_problem(*map(int, case.split("x")))
        if case == "200x7":
            write_csv(out / "examples.csv", showcase(p))
        s = direct_start(p)
        for seed in SEEDS:
            r = anneal(p, s, REF, seed, record=True)
            steps = r.trace[1:]
            for move in OPERATORS:
                counts = Counter(x.decision for x in steps if x.operator == move)
                stats.append(
                    dict(
                        case=case,
                        seed=seed,
                        operator=move,
                        draws=sum(counts.values()),
                        **{
                            k: counts[k]
                            for k in (
                                "invalid",
                                "unchanged",
                                "improve",
                                "tie",
                                "accept_worse",
                                "reject",
                            )
                        },
                        records=sum(
                            x.operator == move and x.best_grosz > prev.best_grosz
                            for prev, x in zip(r.trace, steps)
                        ),
                        gain_grosz=sum(
                            x.best_grosz - prev.best_grosz
                            for prev, x in zip(r.trace, steps)
                            if x.operator == move
                        ),
                    )
                )
            for x in r.trace[::30]:
                history.append(
                    {
                        "case": case,
                        "seed": seed,
                        "step": x.step,
                        "best_grosz": x.best_grosz,
                        "current_grosz": x.current_grosz,
                    }
                )
            if seed == SEEDS.start:
                for label, cfg in [
                    ("main", REF),
                    ("hot", replace(REF, initial_pln=200000)),
                ]:
                    trace = anneal(p, s, cfg, seed, record=True).trace
                    write_csv(
                        out / f"trace-{case}-{label}.csv", [asdict(x) for x in trace]
                    )
        print(case, flush=True)
        del p
    write_csv(out / "decisions.csv", stats)
    write_csv(out / "progress.csv", history)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/sa_grid"))
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    replay(args.out)
