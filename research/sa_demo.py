"""Przykład offline na 10 lotniskach i 30 dniach, z formatem eksportu z mastera."""

import argparse
from dataclasses import asdict
from pathlib import Path

from samoloty_najw_zysk.annealing import COOLING, STARTS
from samoloty_najw_zysk.cli import OptimizationResult, write_results_csv
from samoloty_najw_zysk.neighborhoods import MODES
from samoloty_najw_zysk.weights import add_weights_argument

from .sa_study import SAConfig, anneal, initial_schedule, problem_for, write_csv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", choices=STARTS, default="profit_time")
    parser.add_argument("--moves", choices=MODES, default="classic")
    parser.add_argument("--seed", type=int, default=30)
    parser.add_argument("--steps", type=int, default=SAConfig.steps)
    parser.add_argument("--t0", type=float, default=500)
    parser.add_argument("--end", type=float, default=SAConfig.final_pln)
    parser.add_argument("--level", type=int, default=SAConfig.per_level)
    parser.add_argument("--cooling", choices=COOLING, default=SAConfig.cooling)
    parser.add_argument("--alpha", type=float)
    add_weights_argument(parser)
    parser.add_argument("--out", type=Path, default=Path("results/demo"))
    args = parser.parse_args()
    if args.sa_weights and args.moves != "classic":
        parser.error("Wybierz albo --moves, albo --sa-weights.")
    try:
        cfg = SAConfig(
            args.steps,
            args.t0,
            args.end,
            args.cooling,
            args.level,
            args.alpha,
            weights=args.sa_weights,
        )
    except ValueError as exc:
        parser.error(str(exc))
    p = problem_for(10, 30)
    result = anneal(
        p,
        initial_schedule(p, args.start),
        cfg,
        args.seed,
        record=True,
        moves=args.moves,
    )
    write_results_csv(
        [
            OptimizationResult(
                "sa", result.schedule, result.operating_profit_grosz, args.start
            )
        ],
        p,
        args.out / "plan.csv",
    )
    write_csv(args.out / "trace.csv", [asdict(entry) for entry in result.trace])
    print(
        f"SA | {len(result.schedule)} lotów | {result.operating_profit_grosz / 100:.2f} PLN | rekord w kroku {result.best_step} | {args.out}"
    )


if __name__ == "__main__":
    main()
