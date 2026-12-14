import argparse

from .calculations import monthly_result_grosz
from .data_loader import build_problem
from .exact import solve_exact
from .models import FlightSchedule, Problem
from .search import SearchResult, optimize


def _format_money(grosz: int) -> str:
    sign = "-" if grosz < 0 else ""
    whole, cents = divmod(abs(grosz), 100)
    return f"{sign}{whole:,}".replace(",", " ") + f",{cents:02d} zł"


def _format_slot(slot: int, problem: Problem) -> str:
    if slot == problem.parameters.horizon_slots:
        return "koniec 30. dnia"
    day, slot_in_day = divmod(slot, 96)
    minutes = slot_in_day * 15
    return f"dzień {day + 1}, {minutes // 60:02d}:{minutes % 60:02d}"


def _print_result(
    label: str,
    schedule: FlightSchedule,
    operating_profit_grosz: int,
    problem: Problem,
) -> None:
    print(f"\n{label}")
    print(f"  Loty: {len(schedule)}")
    print(f"  Wynik operacyjny F(X): {_format_money(operating_profit_grosz)}")
    print(
        "  Wynik po koszcie załogi Z(X): "
        f"{_format_money(monthly_result_grosz(problem, schedule))}"
    )
    if not schedule.flights:
        print("  Brak wykonalnych lotów kończących się powrotem do bazy.")
        return

    for index, flight in enumerate(schedule.flights, start=1):
        route = problem.routes[(flight.origin, flight.destination)]
        arrival_slot = flight.departure_slot + route.duration_slots
        print(
            f"  {index:>3}. {_format_slot(flight.departure_slot, problem)} "
            f"{flight.origin} → {flight.destination}; "
            f"lądowanie: {_format_slot(arrival_slot, problem)}"
        )


def _print_heuristic(result: SearchResult, problem: Problem) -> None:
    _print_result(
        f"Heurystyka lokalna (start: {result.start_name})",
        result.schedule,
        result.operating_profit_grosz,
        problem,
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
    print(
        f"Lotniska: {len(problem.airports)}; możliwe kierunki w zasięgu: "
        f"{len(problem.routes)}; baza: {problem.hub}; "
        f"stany samolotów OpenSky: {problem.live_aircraft_states}."
    )
    if not problem.routes:
        print("Brak par lotnisk spełniających ograniczenie zasięgu.")
    elif not problem.outgoing[problem.hub]:
        print(
            "W pobranej próbce nie ma trasy wylotowej z bazy; "
            "harmonogram zamknięty w bazie będzie pusty."
        )

    if args.method in {"dp", "all"}:
        exact = solve_exact(problem)
        _print_result(
            "Optimum programowania dynamicznego",
            exact.schedule,
            exact.operating_profit_grosz,
            problem,
        )

    if args.method in {"heuristic", "all"}:
        result = optimize(
            problem,
            iterations=args.iterations,
            neighbor_samples=args.samples,
            seed=args.seed,
        )
        _print_heuristic(result, problem)


if __name__ == "__main__":
    main()
