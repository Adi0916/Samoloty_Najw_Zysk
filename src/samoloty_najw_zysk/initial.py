from .calculations import schedule_profit_grosz
from .models import Flight, FlightSchedule, Problem, Route
from .moves import repair


def fastest_returns(
    problem: Problem,
    airport: str,
    maximum_flights: int = 3,
) -> tuple[Route, ...] | None:
    if airport == problem.hub:
        return ()

    best_path = None
    best_duration = None

    def search(
        current: str,
        visited: set[str],
        path: tuple[Route, ...],
    ) -> None:
        nonlocal best_path, best_duration

        if current == problem.hub:
            duration = sum(route.duration_slots for route in path)
            duration += problem.parameters.turnaround_slots * (len(path) - 1)
            if best_duration is None or duration < best_duration:
                best_path = path
                best_duration = duration
            return
        if len(path) >= maximum_flights:
            return

        for route in problem.outgoing[current]:
            if route.destination in visited:
                continue
            search(
                route.destination,
                visited | {route.destination},
                path + (route,),
            )

    search(airport, {airport}, ())
    return best_path


def construct_greedy(problem: Problem, strategy: str) -> FlightSchedule:
    if strategy not in {"farthest", "profit_cost"}:
        raise ValueError(f"Nieznana strategia konstrukcji: {strategy!r}.")

    prefix = []
    current_airport = problem.hub
    ready_slot = 0
    visited = {problem.hub}
    best_schedule = FlightSchedule()
    best_profit = 0

    while ready_slot < problem.parameters.horizon_slots:
        candidates = []
        for route in problem.outgoing[current_airport]:
            if route.destination in visited:
                continue

            return_path = fastest_returns(problem, route.destination)
            if return_path is None:
                continue

            flight = Flight(current_airport, route.destination, ready_slot)
            closed = _close_schedule(
                problem,
                prefix + [flight],
                ready_slot + route.duration_slots + problem.parameters.turnaround_slots,
                return_path,
            )
            if closed is None:
                continue

            profit = problem.market[(route.origin, route.destination)].profit_grosz[
                ready_slot
            ]
            if strategy == "farthest":
                ranking = route.distance_km
            else:
                ranking = profit / route.variable_cost_grosz
            candidates.append((ranking, profit, route, flight, closed))

        if not candidates:
            break

        _, _, selected_route, selected_flight, closed_schedule = max(
            candidates,
            key=lambda candidate: (
                candidate[0],
                candidate[1],
                candidate[2].destination,
            ),
        )
        prefix.append(selected_flight)
        current_airport = selected_route.destination
        visited.add(current_airport)
        ready_slot = (
            selected_flight.departure_slot
            + selected_route.duration_slots
            + problem.parameters.turnaround_slots
        )

        closed_profit = schedule_profit_grosz(problem, closed_schedule)
        if closed_profit > best_profit:
            best_schedule = closed_schedule
            best_profit = closed_profit

    return best_schedule


def construct_profit_time(problem: Problem) -> FlightSchedule:
    prefix = []
    current_airport = problem.hub
    ready_slot = 0
    best_schedule = FlightSchedule()
    best_profit = 0

    while ready_slot < problem.parameters.horizon_slots:
        candidates = []
        latest_departure = min(
            ready_slot + 32,
            problem.parameters.horizon_slots - 1,
        )

        for route in problem.outgoing[current_airport]:
            return_path = fastest_returns(problem, route.destination)
            if return_path is None:
                continue

            for departure_slot in range(ready_slot, latest_departure + 1):
                flight_profit = problem.market[
                    (route.origin, route.destination)
                ].profit_grosz[departure_slot]
                if flight_profit <= 0:
                    continue

                flight = Flight(route.origin, route.destination, departure_slot)
                closed = _close_schedule(
                    problem,
                    prefix + [flight],
                    departure_slot
                    + route.duration_slots
                    + problem.parameters.turnaround_slots,
                    return_path,
                )
                if closed is None:
                    continue

                occupied_slots = (
                    departure_slot
                    - ready_slot
                    + route.duration_slots
                    + problem.parameters.turnaround_slots
                )
                candidates.append(
                    (
                        flight_profit / occupied_slots,
                        flight_profit,
                        -departure_slot,
                        route,
                        flight,
                        closed,
                    )
                )

        if not candidates:
            break

        _, _, _, selected_route, selected_flight, closed_schedule = max(
            candidates,
            key=lambda candidate: candidate[:3],
        )
        prefix.append(selected_flight)
        current_airport = selected_route.destination
        ready_slot = (
            selected_flight.departure_slot
            + selected_route.duration_slots
            + problem.parameters.turnaround_slots
        )

        closed_profit = schedule_profit_grosz(problem, closed_schedule)
        if closed_profit > best_profit:
            best_schedule = closed_schedule
            best_profit = closed_profit

    return best_schedule


def _close_schedule(
    problem: Problem,
    prefix: list[Flight],
    ready_slot: int,
    return_path: tuple[Route, ...],
) -> FlightSchedule | None:
    flights = list(prefix)
    for route in return_path:
        flights.append(Flight(route.origin, route.destination, ready_slot))
        ready_slot += route.duration_slots
        if route.destination != problem.hub:
            ready_slot += problem.parameters.turnaround_slots

    repaired = repair(problem, flights)
    return repaired
