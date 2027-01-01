import random

from .models import Flight, FlightSchedule, Problem


def repair(problem: Problem, flights: list[Flight]) -> FlightSchedule | None:
    repaired = []
    current_airport = problem.hub
    ready_slot = 0
    horizon = problem.parameters.horizon_slots

    for flight in flights:
        if flight.origin != current_airport:
            return None
        route = problem.routes.get((flight.origin, flight.destination))
        if route is None:
            return None

        departure_slot = max(ready_slot, flight.departure_slot)
        landing_slot = departure_slot + route.duration_slots
        if departure_slot >= horizon or landing_slot > horizon:
            return None

        repaired.append(
            flight if departure_slot == flight.departure_slot
            else Flight(flight.origin, flight.destination, departure_slot)
        )
        current_airport = flight.destination
        ready_slot = landing_slot + problem.parameters.turnaround_slots

    if current_airport != problem.hub:
        return None
    return FlightSchedule(tuple(repaired))


def shift_flight(
    problem: Problem,
    schedule: FlightSchedule,
    index: int,
    delta_slots: int,
) -> FlightSchedule | None:
    if not 0 <= index < len(schedule):
        return None
    if not 1 <= abs(delta_slots) <= 8:
        return None

    flights = list(schedule.flights)
    shifted_slot = flights[index].departure_slot + delta_slots
    route = problem.routes[(flights[index].origin, flights[index].destination)]
    ready_slot = 0
    if index:
        previous = flights[index - 1]
        previous_route = problem.routes[(previous.origin, previous.destination)]
        ready_slot = (
            previous.departure_slot
            + previous_route.duration_slots
            + problem.parameters.turnaround_slots
        )
    if shifted_slot < ready_slot:
        return None

    flight = flights[index]
    flights[index] = Flight(flight.origin, flight.destination, shifted_slot)
    if shifted_slot + route.duration_slots > problem.parameters.horizon_slots:
        return None
    return repair(problem, flights)


def insert_loop(
    problem: Problem,
    schedule: FlightSchedule,
    index: int,
    intermediate_airport: str,
) -> FlightSchedule | None:
    if not 0 <= index <= len(schedule):
        return None

    origin = problem.hub if index == 0 else schedule.flights[index - 1].destination
    if (origin, intermediate_airport) not in problem.routes:
        return None
    if (intermediate_airport, origin) not in problem.routes:
        return None

    flights = list(schedule.flights)
    flights[index:index] = [
        Flight(origin, intermediate_airport, 0),
        Flight(intermediate_airport, origin, 0),
    ]
    return repair(problem, flights)


def detour(
    problem: Problem,
    schedule: FlightSchedule,
    index: int,
    intermediate_airport: str,
) -> FlightSchedule | None:
    if not 0 <= index < len(schedule):
        return None

    replaced = schedule.flights[index]
    if (replaced.origin, intermediate_airport) not in problem.routes:
        return None
    if (intermediate_airport, replaced.destination) not in problem.routes:
        return None

    flights = list(schedule.flights)
    flights[index:index + 1] = [
        Flight(replaced.origin, intermediate_airport, replaced.departure_slot),
        Flight(intermediate_airport, replaced.destination, replaced.departure_slot),
    ]
    return repair(problem, flights)


def remove_subsequence(
    problem: Problem,
    schedule: FlightSchedule,
    first_index: int,
    last_index: int,
) -> FlightSchedule | None:
    if not 0 <= first_index <= last_index < len(schedule):
        return None

    first = schedule.flights[first_index]
    last = schedule.flights[last_index]
    if first.origin == last.destination:
        replacement = []
    elif (first.origin, last.destination) in problem.routes:
        replacement = [
            Flight(first.origin, last.destination, first.departure_slot)
        ]
    else:
        return None

    flights = list(schedule.flights)
    flights[first_index:last_index + 1] = replacement
    return repair(problem, flights)


def sample_neighbor(
    problem: Problem,
    schedule: FlightSchedule,
    rng: random.Random,
) -> FlightSchedule | None:
    return apply_operator(problem, schedule, rng, rng.choice(CLASSIC))


CLASSIC = ("shift", "loop", "detour", "remove")


def apply_operator(problem, schedule, rng, operator):
    """Zastosuj tylko wskazany ruch, bez ponownego losowania rodziny."""
    if operator not in CLASSIC:
        raise ValueError(f"Nieznany ruch: {operator}")
    if operator == "shift":
        if not schedule.flights:
            return None
        index = rng.randrange(len(schedule))
        delta = rng.choice((-1, 1)) * rng.randint(1, 8)
        return shift_flight(problem, schedule, index, delta)

    if operator == "loop":
        index = rng.randrange(len(schedule) + 1)
        origin = problem.hub if index == 0 else schedule.flights[index - 1].destination
        if hasattr(problem.outgoing, "draw_via"):
            via = problem.outgoing.draw_via(origin, origin, rng)
            return insert_loop(problem, schedule, index, via) if via else None
        intermediates = [
            route.destination
            for route in problem.outgoing[origin]
            if (route.destination, origin) in problem.routes
        ]
        if not intermediates:
            return None
        return insert_loop(problem, schedule, index, rng.choice(intermediates))

    if operator == "detour":
        if not schedule.flights:
            return None
        index = rng.randrange(len(schedule))
        flight = schedule.flights[index]
        if hasattr(problem.outgoing, "draw_via"):
            via = problem.outgoing.draw_via(flight.origin, flight.destination, rng)
            return detour(problem, schedule, index, via) if via else None
        intermediates = [
            route.destination
            for route in problem.outgoing[flight.origin]
            if (route.destination, flight.destination) in problem.routes
        ]
        if not intermediates:
            return None
        return detour(problem, schedule, index, rng.choice(intermediates))

    if not schedule.flights:
        return None
    first_index = rng.randrange(len(schedule))
    last_index = rng.randrange(first_index, len(schedule))
    return remove_subsequence(problem, schedule, first_index, last_index)
