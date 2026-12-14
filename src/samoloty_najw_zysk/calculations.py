import math

from .models import Airport, FlightSchedule, MarketData, Parameters, Problem, Route


EARTH_RADIUS_KM = 6371.0
AIRPORT_BASE_COST_GROSZ = {
    "large_airport": 225_000,
    "medium_airport": 140_000,
}
ALPHA_BY_HOUR = (
    0.24,
    0.24,
    0.24,
    0.24,
    0.24,
    0.24,
    1.35,
    1.35,
    1.35,
    1.35,
    1.04,
    1.04,
    1.04,
    1.04,
    1.04,
    1.04,
    1.04,
    1.35,
    1.35,
    1.35,
    1.35,
    0.70,
    0.70,
    0.70,
)


def great_circle_distance_km(origin: Airport, destination: Airport) -> float:
    return great_circle_distance_coordinates_km(
        origin.latitude,
        origin.longitude,
        destination.latitude,
        destination.longitude,
    )


def great_circle_distance_coordinates_km(
    latitude_1: float,
    longitude_1: float,
    latitude_2: float,
    longitude_2: float,
) -> float:
    latitude_1_radians = math.radians(latitude_1)
    latitude_2_radians = math.radians(latitude_2)
    latitude_difference = latitude_2_radians - latitude_1_radians
    longitude_difference = math.radians(longitude_2 - longitude_1)

    haversine = (
        math.sin(latitude_difference / 2) ** 2
        + math.cos(latitude_1_radians)
        * math.cos(latitude_2_radians)
        * math.sin(longitude_difference / 2) ** 2
    )
    central_angle = 2 * math.atan2(math.sqrt(haversine), math.sqrt(1 - haversine))
    return EARTH_RADIUS_KM * central_angle


def flight_time_hours(distance_km: float, parameters: Parameters) -> float:
    return distance_km / parameters.cruise_speed_kmh


def flight_duration_slots(distance_km: float, parameters: Parameters) -> int:
    duration = flight_time_hours(distance_km, parameters)
    return math.ceil(duration / parameters.slot_length_hours)


def route_variable_cost_grosz(
    origin: Airport,
    destination: Airport,
    distance_km: float,
    parameters: Parameters,
) -> int:
    duration_hours = flight_time_hours(distance_km, parameters)
    fuel_cost_grosz = (
        duration_hours
        * parameters.fuel_burn_liters_per_hour
        * parameters.fuel_price_grosz_per_liter
    )
    airport_cost_grosz = (
        AIRPORT_BASE_COST_GROSZ[origin.airport_type]
        + AIRPORT_BASE_COST_GROSZ[destination.airport_type]
    )
    other_cost_grosz = (
        120_000 * duration_hours + 50 * distance_km
    )
    return round(fuel_cost_grosz + airport_cost_grosz + other_cost_grosz)


def market_multiplier(slot: int) -> float:
    day = (slot // 96) % 7
    hour = (slot % 96) // 4
    weekday_multiplier = 1.15 if day in {0, 4, 6} else 0.95
    return ALPHA_BY_HOUR[hour] * weekday_multiplier


def build_market_data(
    route: Route,
    horizon_slots: int,
    parameters: Parameters,
) -> MarketData:
    # Anonymous live states provide airport activity, not route-level flight history.
    base_demand = 95 + min(60, route.airport_activity)
    base_price = 220 + 0.42 * round(route.distance_km, 2)

    demand = []
    prices = []
    profits = []
    for slot in range(horizon_slots):
        multiplier = market_multiplier(slot)
        passengers = round(base_demand * multiplier)
        ticket_price_grosz = round(base_price * (0.85 + 0.20 * multiplier) * 100)
        served_passengers = min(parameters.aircraft_capacity, passengers)

        demand.append(passengers)
        prices.append(ticket_price_grosz)
        profits.append(
            served_passengers * ticket_price_grosz - route.variable_cost_grosz
        )

    return MarketData(tuple(demand), tuple(prices), tuple(profits))


def schedule_profit_grosz(problem: Problem, schedule: FlightSchedule) -> int:
    return sum(
        problem.market[(flight.origin, flight.destination)].profit_grosz[
            flight.departure_slot
        ]
        for flight in schedule.flights
    )


def monthly_result_grosz(problem: Problem, schedule: FlightSchedule) -> int:
    return schedule_profit_grosz(problem, schedule) - problem.parameters.crew_cost_grosz
