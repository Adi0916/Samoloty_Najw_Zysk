from dataclasses import dataclass

from .models import Flight, FlightSchedule, Problem
from .validation import validate_schedule


@dataclass(frozen=True)
class ExactSolution:
    schedule: FlightSchedule
    operating_profit_grosz: int


def solve_exact(problem: Problem) -> ExactSolution:
    horizon = problem.parameters.horizon_slots
    airport_codes = tuple(problem.airports)
    values: dict[str, list[int | None]] = {
        code: [None] * (horizon + 1) for code in airport_codes
    }
    choices: dict[str, list[str | None]] = {
        code: [None] * horizon for code in airport_codes
    }

    values[problem.hub][horizon] = 0

    for slot in range(horizon - 1, -1, -1):
        for origin in airport_codes:
            best_value = values[origin][slot + 1]
            best_destination = None

            for route in problem.outgoing[origin]:
                landing_slot = slot + route.duration_slots
                if landing_slot > horizon:
                    continue

                ready_slot = landing_slot + problem.parameters.turnaround_slots
                if route.destination == problem.hub and ready_slot > horizon:
                    future_profit = 0
                elif ready_slot > horizon:
                    continue
                else:
                    future_profit = values[route.destination][ready_slot]
                    if future_profit is None:
                        continue

                flight_profit = problem.market[(origin, route.destination)].profit_grosz[
                    slot
                ]
                candidate_value = flight_profit + future_profit
                if best_value is None or candidate_value > best_value:
                    best_value = candidate_value
                    best_destination = route.destination

            values[origin][slot] = best_value
            choices[origin][slot] = best_destination

    schedule = _reconstruct_schedule(problem, choices)
    errors = validate_schedule(schedule, problem)
    if errors:
        raise RuntimeError(
            "Solver DP utworzył niepoprawny harmonogram: " + "; ".join(errors)
        )

    return ExactSolution(
        schedule=schedule,
        operating_profit_grosz=sum(
            problem.market[(flight.origin, flight.destination)].profit_grosz[
                flight.departure_slot
            ]
            for flight in schedule.flights
        ),
    )


def _reconstruct_schedule(
    problem: Problem,
    choices: dict[str, list[str | None]],
) -> FlightSchedule:
    flights = []
    current_airport = problem.hub
    slot = 0
    horizon = problem.parameters.horizon_slots

    while slot < horizon:
        destination = choices[current_airport][slot]
        if destination is None:
            slot += 1
            continue

        route = problem.routes[(current_airport, destination)]
        flights.append(Flight(current_airport, destination, slot))
        landing_slot = slot + route.duration_slots
        current_airport = destination
        next_ready_slot = landing_slot + problem.parameters.turnaround_slots
        if current_airport == problem.hub and next_ready_slot > horizon:
            break
        slot = next_ready_slot

    return FlightSchedule(tuple(flights))
