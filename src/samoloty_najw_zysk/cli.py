import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

from .annealing import COOLING, STARTS, SAConfig, anneal, initial_schedule
from .calculations import monthly_result_grosz
from .data_loader import DEFAULT_AIRPORTS_CSV, build_problem
from .exact import solve_exact
from .models import FlightSchedule, Problem
from .neighborhoods import MODES
from .search import optimize
from .weights import add_weights_argument


OUTPUT_CSV_PATH = DEFAULT_AIRPORTS_CSV.with_name("wynik_harmonogramu.csv")
CSV_FIELDS = (
    "method",
    "record_type",
    "heuristic_start",
    "flight_number",
    "flight_count",
    "operating_profit_pln",
    "monthly_result_pln",
    "hub_icao",
    "airport_count",
    "route_count",
    "live_aircraft_state_count",
    "origin_icao",
    "destination_icao",
    "departure_slot",
    "departure_time",
    "arrival_slot",
    "arrival_time",
)


@dataclass(frozen=True)
class OptimizationResult:
    method: str
    schedule: FlightSchedule
    operating_profit_grosz: int
    heuristic_start: str = ""


def _format_money_for_csv(grosz: int) -> str:
    sign = "-" if grosz < 0 else ""
    whole, cents = divmod(abs(grosz), 100)
    return f"{sign}{whole}.{cents:02d}"


def _format_slot(slot: int, problem: Problem) -> str:
    if slot == problem.parameters.horizon_slots:
        return "koniec 30. dnia"
    day, slot_in_day = divmod(slot, 96)
    minutes = slot_in_day * 15
    return f"dzień {day + 1}, {minutes // 60:02d}:{minutes % 60:02d}"


def write_results_csv(
    results: list[OptimizationResult],
    problem: Problem,
    output_path: Path = OUTPUT_CSV_PATH,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
        writer.writeheader()

        for result in results:
            writer.writerow(
                {
                    "method": result.method,
                    "record_type": "summary",
                    "heuristic_start": result.heuristic_start,
                    "flight_count": len(result.schedule),
                    "operating_profit_pln": _format_money_for_csv(
                        result.operating_profit_grosz
                    ),
                    "monthly_result_pln": _format_money_for_csv(
                        monthly_result_grosz(problem, result.schedule)
                    ),
                    "hub_icao": problem.hub,
                    "airport_count": len(problem.airports),
                    "route_count": len(problem.routes),
                    "live_aircraft_state_count": problem.live_aircraft_states,
                }
            )
            for index, flight in enumerate(result.schedule.flights, start=1):
                route = problem.routes[(flight.origin, flight.destination)]
                arrival_slot = flight.departure_slot + route.duration_slots
                writer.writerow(
                    {
                        "method": result.method,
                        "record_type": "flight",
                        "heuristic_start": result.heuristic_start,
                        "flight_number": index,
                        "origin_icao": flight.origin,
                        "destination_icao": flight.destination,
                        "departure_slot": flight.departure_slot,
                        "departure_time": _format_slot(
                            flight.departure_slot, problem
                        ),
                        "arrival_slot": arrival_slot,
                        "arrival_time": _format_slot(arrival_slot, problem),
                    }
                )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Wyznacza miesięczny harmonogram na podstawie lotniska.csv "
            "i anonimowych danych OpenSky."
        )
    )
    parser.add_argument("--hub", default="EPWA", help="Kod ICAO bazy (domyślnie EPWA).")
    parser.add_argument(
        "--method",
        choices=("dp", "heuristic", "all", "sa", "all-sa"),
        default="all",
        help="all zachowuje DP i LS, sa uruchamia wyżarzanie, all-sa łączy trzy metody.",
    )
    parser.add_argument("--iterations", type=int, default=600)
    parser.add_argument("--samples", type=int, default=24)
    parser.add_argument("--seed", type=int)
    parser.add_argument(
        "--moves", choices=MODES, default="classic",
        help="Zestaw ruchów dla LS i SA. Domyślnie cztery ruchy z mastera.",
    )
    sa = parser.add_argument_group("Symulowane wyżarzanie")
    sa.add_argument("--sa-start", choices=STARTS, default="profit_time")
    sa.add_argument("--sa-steps", type=int, default=SAConfig.steps)
    sa.add_argument(
        "--sa-t0", type=float, default=SAConfig.initial_pln, help="Temperatura początkowa w PLN"
    )
    sa.add_argument(
        "--sa-end", type=float, default=SAConfig.final_pln, help="Temperatura końcowa w PLN"
    )
    sa.add_argument("--sa-cooling", choices=COOLING, default=SAConfig.cooling)
    sa.add_argument("--sa-level", type=int, default=SAConfig.per_level, help="Próby na poziom")
    sa.add_argument("--sa-alpha", type=float, help="Opcjonalny mnożnik geometryczny na poziom")
    add_weights_argument(sa)
    args = parser.parse_args()
    if args.sa_weights and (args.method not in {"sa", "all-sa"} or args.moves != "classic"):
        parser.error("--sa-weights wymaga metody sa lub all-sa i zastępuje domyślne --moves.")

    if args.method in {"sa", "all-sa"}:
        try:
            config = SAConfig(
                steps=args.sa_steps,
                initial_pln=args.sa_t0,
                final_pln=args.sa_end,
                cooling=args.sa_cooling,
                per_level=args.sa_level,
                alpha=args.sa_alpha,
                weights=args.sa_weights,
            )
        except ValueError as error:
            parser.error(str(error))

    problem = build_problem(hub=args.hub)
    results: list[OptimizationResult] = []

    if args.method in {"dp", "all", "all-sa"}:
        exact = solve_exact(problem)
        results.append(
            OptimizationResult(
                method="dp",
                schedule=exact.schedule,
                operating_profit_grosz=exact.operating_profit_grosz,
            )
        )

    if args.method in {"heuristic", "all", "all-sa"}:
        heuristic = optimize(
            problem,
            iterations=args.iterations,
            neighbor_samples=args.samples,
            seed=args.seed,
            moves=args.moves,
        )
        results.append(
            OptimizationResult(
                method="heuristic",
                schedule=heuristic.schedule,
                operating_profit_grosz=heuristic.operating_profit_grosz,
                heuristic_start=heuristic.start_name,
            )
        )

    if args.method in {"sa", "all-sa"}:
        start = initial_schedule(problem, args.sa_start)
        result = anneal(problem, start, config, args.seed, moves=args.moves)
        results.append(
            OptimizationResult(
                method="sa",
                schedule=result.schedule,
                operating_profit_grosz=result.operating_profit_grosz,
                heuristic_start=args.sa_start,
            )
        )

    write_results_csv(results, problem)


if __name__ == "__main__":
    main()
