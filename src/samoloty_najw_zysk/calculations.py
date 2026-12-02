import math
from .models import Route


CRUISE_SPEED = 680
FUEL_BURN = 2400
FUEL_PRICE = 5.80
SLOT_LENGTH = 0.25


def flight_time_hours(route: Route) -> float:
    return route.distance_km / CRUISE_SPEED


def flight_duration_slots(route: Route) -> int:
    return math.ceil(
        flight_time_hours(route) / SLOT_LENGTH
    )


def fuel_cost(route: Route) -> float:
    return (
        flight_time_hours(route)
        * FUEL_BURN
        * FUEL_PRICE
    )
