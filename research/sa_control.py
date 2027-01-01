"""Kontrola wpływu akceptacji strat. Używa tej samej pętli SA i strumienia RNG."""

import argparse
from pathlib import Path
from time import perf_counter

from .sa_study import (
    SAConfig,
    anneal,
    initial_schedule,
    problem_for,
    schedule_profit_grosz,
    solve_exact,
    summary,
    validate_schedule,
    write_csv,
)


def control(out: Path, repeats: int = 30) -> None:
    if repeats < 1:
        raise ValueError("Wymagane co najmniej jedno powtórzenie.")
    out.mkdir(exist_ok=True, parents=True)
    # Nawet 1 gr straty daje exp(-1000) == 0 w zmiennoprzecinkowej arytmetyce Pythona.
    cfg = SAConfig(initial_pln=0.00001, final_pln=0.00001)
    records, summaries = [], []
    for n, days in ((5, 7), (3, 1), (10, 30), (100, 1)):
        p = problem_for(n, days)
        optimum = solve_exact(p).operating_profit_grosz
        name = "empty" if n == 100 else "profit_time"
        start = initial_schedule(p, name)
        first = 0 if n == 5 else repeats
        group = []
        for seed in range(first, first + repeats):
            t = perf_counter()
            result = anneal(p, start, cfg, seed)
            ms = (perf_counter() - t) * 1000
            value = result.operating_profit_grosz
            if (
                result.accepted_worse
                or validate_schedule(result.schedule, p)
                or schedule_profit_grosz(p, result.schedule) != value
                or not 0 <= value <= optimum
            ):
                raise RuntimeError("Niespójny wynik kontrolny.")
            group.append(
                {
                    "case": f"{n}x{days}",
                    "variant": "control",
                    "method": "sa",
                    "seed": seed,
                    "start": name,
                    "attempts": cfg.steps,
                    "t0": cfg.initial_pln,
                    "end": cfg.final_pln,
                    "dp_grosz": optimum,
                    "profit_grosz": value,
                    "profit_pln": value / 100,
                    "gap_pct": round(100 * (optimum - value) / optimum, 9)
                    if optimum
                    else 0,
                    "invalid": result.invalid,
                    "unchanged": result.unchanged,
                    "improved": result.improved,
                    "tied": result.tied,
                    "worse": result.worse,
                    "accepted_worse": 0,
                    "best_step": result.best_step,
                    "ms": round(ms, 4),
                }
            )
        records.extend(group)
        summaries.append(summary(group))
    write_csv(out / "control.csv", records)
    write_csv(out / "control-summary.csv", summaries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/sa"))
    parser.add_argument("--repeats", type=int, default=30)
    args = parser.parse_args()
    control(args.out, args.repeats)
