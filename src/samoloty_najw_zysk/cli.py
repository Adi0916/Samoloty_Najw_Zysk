import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

from .calculations import monthly_result_grosz
from .data_loader import DEFAULT_AIRPORTS_CSV, build_problem
from .exact import solve_exact
from .models import FlightSchedule, Problem
from .search import optimize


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
        choices=("dp", "heuristic", "all"),
        default="all",
        help="Solver dokładny, heurystyka lokalna albo oba.",
    )
    parser.add_argument("--iterations", type=int, default=600)
    parser.add_argument("--samples", type=int, default=24)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()

    problem = build_problem(hub=args.hub)
    results: list[OptimizationResult] = []

    if args.method in {"dp", "all"}:
        exact = solve_exact(problem)
        results.append(
            OptimizationResult(
                method="dp",
                schedule=exact.schedule,
                operating_profit_grosz=exact.operating_profit_grosz,
            )
        )

    if args.method in {"heuristic", "all"}:
        heuristic = optimize(
            problem,
            iterations=args.iterations,
            neighbor_samples=args.samples,
            seed=args.seed,
        )
        results.append(
            OptimizationResult(
                method="heuristic",
                schedule=heuristic.schedule,
                operating_profit_grosz=heuristic.operating_profit_grosz,
                heuristic_start=heuristic.start_name,
            )
        )

    write_results_csv(results, problem)


if __name__ == "__main__":
    main()
