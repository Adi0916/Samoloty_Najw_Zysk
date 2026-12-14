from .models import FlightSchedule, Problem, Route


def validate_route(route: Route, problem: Problem) -> list[str]:
    errors = []
    if route.origin not in problem.airports:
        errors.append(f"Nieznane lotnisko wylotu: {route.origin}.")
    if route.destination not in problem.airports:
        errors.append(f"Nieznane lotnisko przylotu: {route.destination}.")
    if route.origin == route.destination:
        errors.append("Lotnisko wylotu i przylotu nie mogą być takie same.")
    if route.distance_km <= 0:
        errors.append("Dystans musi być większy od zera.")
    elif route.distance_km > problem.parameters.maximum_range_km:
        errors.append(
            "Dystans przekracza maksymalny zasięg "
            f"{problem.parameters.maximum_range_km:g} km."
        )
    if route.duration_slots <= 0:
        errors.append("Czas lotu musi być większy od zera.")
    if route.variable_cost_grosz < 0:
        errors.append("Koszt zmienny lotu nie może być ujemny.")
    if route.airport_activity < 0:
        errors.append("Wskaźnik aktywności lotnisk nie może być ujemny.")
    return errors


def validate_schedule(
    schedule: FlightSchedule,
    problem: Problem,
) -> list[str]:
    errors = []
    current_airport = problem.hub
    ready_slot = 0
    horizon = problem.parameters.horizon_slots

    for index, flight in enumerate(schedule.flights, start=1):
        if flight.origin != current_airport:
            errors.append(
                f"Lot {index} rozpoczyna się w {flight.origin}, "
                f"a samolot znajduje się w {current_airport}."
            )
        route = problem.routes.get((flight.origin, flight.destination))
        if route is None:
            errors.append(
                f"Lot {index} korzysta z trasy spoza grafu "
                f"{flight.origin} → {flight.destination}."
            )
            break
        if flight.departure_slot < ready_slot:
            errors.append(
                f"Lot {index} rozpoczyna się przed zakończeniem obsługi naziemnej."
            )
        if not 0 <= flight.departure_slot < horizon:
            errors.append(f"Slot wylotu lotu {index} wykracza poza horyzont.")
        if flight.departure_slot + route.duration_slots > horizon:
            errors.append(f"Lot {index} kończy się po horyzoncie planowania.")

        current_airport = flight.destination
        ready_slot = flight.departure_slot + route.duration_slots
        if index < len(schedule.flights):
            ready_slot += problem.parameters.turnaround_slots

    if current_airport != problem.hub:
        errors.append("Harmonogram musi kończyć się w bazie.")
    return errors


def is_schedule_valid(schedule: FlightSchedule, problem: Problem) -> bool:
    return not validate_schedule(schedule, problem)


def validate_routes(routes: list[Route], problem: Problem) -> dict[int, list[str]]:
    return {
        index: errors
        for index, route in enumerate(routes)
        if (errors := validate_route(route, problem))
    }
