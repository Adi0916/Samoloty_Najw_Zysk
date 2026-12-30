"""Odtwarza wszystkie 120 grup po 10 zmian i porównuje je z search.improve."""

import argparse
import random
from pathlib import Path

from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.neighborhoods import choose_move, propose
from samoloty_najw_zysk.search import improve
from samoloty_najw_zysk.validation import validate_schedule

from .dense_model import dense_problem, direct_start
from .sa_study import write_csv


def difference(old, new):
    a, b = old.flights, new.flights
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[-j - 1] == b[-j - 1]:
        j += 1

    def show(seq):
        return " ".join(
            f"{r.origin}-{r.destination}@{r.departure_slot}"
            for r in seq[i : len(seq) - j]
        )

    return show(a), show(b)


def walk(p, start, mode="smart", seed=30):
    ref = improve(p, start, "profit_time", 120, 10, random.Random(seed), moves=mode)
    rng = random.Random(seed)
    current = start
    rows = []
    for iteration in range(1, 121):
        initial = schedule_profit_grosz(p, current)
        best = current
        high = initial
        selected = None
        for number in range(1, 11):
            op = choose_move(mode, rng)
            detail = op
            if op == "classic" or len(current) < 2:
                copy = random.Random(0)
                copy.setstate(rng.getstate())
                detail = copy.choice(("shift", "loop", "detour", "remove"))
            neighbor = propose(p, current, rng, op)
            score = None
            if neighbor is not None:
                if validate_schedule(neighbor, p):
                    raise ValueError("Niedopuszczalny kandydat")
                score = schedule_profit_grosz(p, neighbor)
                if score > high:
                    best = neighbor
                    high = score
                    selected = len(rows)
            rows.append(
                dict(
                    mode=mode,
                    seed=seed,
                    iteration=iteration,
                    proposal=number,
                    operator=detail,
                    before_grosz=initial,
                    candidate_grosz=score,
                    delta_grosz=score - initial if score is not None else None,
                    status="invalid"
                    if score is None
                    else "unchanged"
                    if neighbor == current
                    else "tie"
                    if score == initial
                    else "better"
                    if score > initial
                    else "worse",
                    selected=0,
                    before_block="",
                    after_block="",
                )
            )
        if selected is not None:
            rows[selected]["selected"] = 1
            rows[selected]["before_block"], rows[selected]["after_block"] = difference(
                current, best
            )
        current = best
        if high != ref.history_grosz[iteration]:
            raise AssertionError("Inna historia")
    if current != ref.schedule:
        raise AssertionError("Inny plan")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/moves"))
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    p, _ = dense_problem(200, 7)
    s = direct_start(p)
    rows = [row for mode in ("classic", "smart", "window") for row in walk(p, s, mode)]
    write_csv(args.out / "ls-200x7.csv", rows)
