"""Badanie wszystkich metod na tych samych losowych planach wejściowych."""

import argparse
import random
from pathlib import Path
from time import perf_counter

from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.neighborhoods import MODES

from .dense_model import dense_problem, verify
from .move_bench import BASE, CASES, SEEDS, SOLVERS, aggregate, execute
from .random_profile import random_profile
from .sa_analysis import read
from .sa_study import write_csv


def study(out, case):
    p, _ = dense_problem(*map(int, case.split("x")))
    dp = int(next(r["dp_grosz"] for r in read(BASE / "info.csv") if r["case"] == case))
    rows, plans = [], []
    for seed in SEEDS:
        profile_seed = 100000 + seed
        start = random_profile(p, profile_seed)
        if not start.flights:
            raise ValueError("Pusty profil")
        initial = schedule_profit_grosz(p, start)
        for i, f in enumerate(start.flights, 1):
            a, b, t = f.origin, f.destination, f.departure_slot
            plans.append(
                {
                    "case": case,
                    "seed": seed,
                    "profile_seed": profile_seed,
                    "index": i,
                    "origin": a,
                    "destination": b,
                    "departure": t,
                    "arrival": t + p.routes[a, b].duration_slots,
                    "profit_grosz": p.market[a, b].profit_grosz[t],
                }
            )
        tasks = [(m, o) for m in SOLVERS for o in MODES]
        random.Random(seed + 119).shuffle(tasks)
        for method, mode in tasks:
            tick = perf_counter()
            result = execute(p, start, method, mode, seed, start_name="random")
            elapsed = (perf_counter() - tick) * 1000
            z = result.operating_profit_grosz
            verify(p, result.schedule, z)
            if not initial <= z <= dp:
                raise ValueError((case, method, mode, seed))
            rows.append(
                {
                    "case": case,
                    "method": method,
                    "mode": mode,
                    "seed": seed,
                    "profile_seed": profile_seed,
                    "start_flights": len(start),
                    "attempts": 1200,
                    "dp_grosz": dp,
                    "initial_grosz": initial,
                    "profit_grosz": z,
                    "gap_pct": round(100 * (dp - z) / dp, 9),
                    "ms": round(elapsed, 4),
                    "flights": len(result.schedule),
                }
            )
        if seed % 5 == 4:
            print(case, seed, flush=True)
    write_csv(out / f"random-{case}.csv", rows)
    write_csv(out / f"starts-{case}.csv", plans)


def combine(out):
    for tag in ("random", "starts"):
        data = [row for c in CASES for row in read(out / "parts" / f"{tag}-{c}.csv")]
        write_csv(out / f"{tag}.csv", data)
        if tag == "random":
            write_csv(
                out / "random-summary.csv",
                [
                    row
                    for c in CASES
                    for row in aggregate([r for r in data if r["case"] == c])
                ],
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/moves"))
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    parser.add_argument("--combine-only", action="store_true")
    args = parser.parse_args()
    folder = args.out / "parts"
    folder.mkdir(exist_ok=True, parents=True)
    if not args.combine_only:
        for case in args.cases:
            study(folder, case)
    if args.combine_only or tuple(args.cases) == CASES:
        combine(args.out)
