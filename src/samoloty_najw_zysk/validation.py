#Walidacja danych tras wykorzystywanych w harmonogramie 
from .models import Route

MAX_RANGE_KM = 6150
AIRCRAFT_CAPACITY = 180


def validate_route(route: Route) -> list[str]:
    #Zwraca listę błędów wykrytych w danych pojedynczej trasy
    errors = []

    if not route.origin or not route.destination:
        errors.append("Lotnisko wylotu i przylotu muszą być podane.")

    if route.origin == route.destination:
        errors.append("Lotnisko wylotu i przylotu nie mogą być takie same.")

    if route.distance <= 0:
        errors.append("Dystans musi być większy od zera.")
    elif route.distance > MAX_RANGE_KM:
        errors.append(f"Dystans przekracza maksymalny zasięg {MAX_RANGE_KM} km.")

    if route.ticket_price < 0:
        errors.append("Cena biletu nie może być ujemna.")

    if route.demand < 0:
        errors.append("Popyt nie może być ujemny.")

    if route.other_cost < 0:
        errors.append("Pozostały koszt operacyjny nie może być ujemny.")

    return errors


def is_route_valid(route: Route) -> bool:
    #Informuje czy trasa przechodzi walidację
    return not validate_route(route)


def validate_routes(routes: list[Route]) -> dict[int, list[str]]:
    #Waliduje listę tras, kluczem wyniku jest indeks błędnej trasy
    return {
        index: errors
        for index, route in enumerate(routes)
        if (errors := validate_route(route))
    }
