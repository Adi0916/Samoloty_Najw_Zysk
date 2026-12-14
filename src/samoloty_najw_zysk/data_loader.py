import csv
import math
from pathlib import Path

from sql.api_client import fetch_current_states

from .calculations import (
    build_market_data,
    flight_duration_slots,
    great_circle_distance_coordinates_km,
    great_circle_distance_km,
    route_variable_cost_grosz,
)
from .models import Airport, Parameters, Problem, Route


PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_AIRPORTS_CSV = PACKAGE_DIR.parent / "dane" / "lotniska.csv"
AIRPORT_HEADERS = {
    "icao_code",
    "airport_name",
    "type",
    "latitude",
    "longitude",
}
AIRPORT_ACTIVITY_RADIUS_KM = 10


def _read_airports(csv_path: Path) -> dict[str, Airport]:
    if not csv_path.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku lotnisk: {csv_path}")

    airports = {}
    with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames is None or not AIRPORT_HEADERS.issubset(reader.fieldnames):
            missing = sorted(AIRPORT_HEADERS - set(reader.fieldnames or ()))
            raise ValueError(
                f"Plik {csv_path} nie zawiera wymaganych kolumn: {', '.join(missing)}."
            )

        for line_number, row in enumerate(reader, start=2):
            code = (row["icao_code"] or "").strip().upper()
            airport_type = (row["type"] or "").strip()
            if not code:
                raise ValueError(f"Brak kodu ICAO w wierszu {line_number} pliku CSV.")
            if code in airports:
                raise ValueError(f"Powtórzony kod lotniska {code} w wierszu {line_number}.")
            if airport_type not in {"large_airport", "medium_airport"}:
                raise ValueError(
                    f"Nieobsługiwany typ lotniska {airport_type!r} "
                    f"w wierszu {line_number}."
                )

            try:
                latitude = float(row["latitude"])
                longitude = float(row["longitude"])
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Nieprawidłowe współrzędne lotniska {code} "
                    f"w wierszu {line_number}."
                ) from error
            if (
                not math.isfinite(latitude)
                or not math.isfinite(longitude)
                or not -90 <= latitude <= 90
                or not -180 <= longitude <= 180
            ):
                raise ValueError(
                    f"Współrzędne lotniska {code} są poza zakresem "
                    f"w wierszu {line_number}."
                )

            airports[code] = Airport(
                code=code,
                name=(row["airport_name"] or "").strip() or code,
                airport_type=airport_type,
                latitude=latitude,
                longitude=longitude,
            )

    return airports


def _airport_activity(
    states: list[list[object]],
    airports: dict[str, Airport],
) -> dict[str, int]:
    activity = {code: 0 for code in airports}

    for state in states:
        if len(state) <= 8 or state[8] not in (True, 1):
            continue
        longitude = state[5]
        latitude = state[6]
        if not isinstance(latitude, (int, float)) or not isinstance(
            longitude, (int, float)
        ):
            continue
        if (
            not math.isfinite(latitude)
            or not math.isfinite(longitude)
            or not -90 <= latitude <= 90
            or not -180 <= longitude <= 180
        ):
            continue

        nearest_code = None
        nearest_distance = AIRPORT_ACTIVITY_RADIUS_KM
        for airport in airports.values():
            distance = great_circle_distance_coordinates_km(
                airport.latitude,
                airport.longitude,
                latitude,
                longitude,
            )
            if distance <= nearest_distance:
                nearest_code = airport.code
                nearest_distance = distance
        if nearest_code is not None:
            activity[nearest_code] += 1

    return activity


def build_problem(
    airport_csv_path: Path = DEFAULT_AIRPORTS_CSV,
    hub: str = "EPWA",
    parameters: Parameters = Parameters(),
    aircraft_states: list[list[object]] | None = None,
) -> Problem:
    airports = _read_airports(Path(airport_csv_path))
    hub_code = hub.strip().upper()
    if hub_code not in airports:
        raise ValueError(f"Lotnisko bazowe {hub_code!r} nie występuje w pliku CSV.")

    if aircraft_states is None:
        aircraft_states = fetch_current_states()
    activity = _airport_activity(aircraft_states, airports)
    routes = {}
    market = {}
    outgoing: dict[str, list[Route]] = {code: [] for code in airports}

    for origin_code, origin in airports.items():
        for destination_code, destination in airports.items():
            if origin_code == destination_code:
                continue

            distance = great_circle_distance_km(origin, destination)
            if not 0 < distance <= parameters.maximum_range_km:
                continue

            route = Route(
                origin=origin_code,
                destination=destination_code,
                distance_km=distance,
                duration_slots=flight_duration_slots(distance, parameters),
                variable_cost_grosz=route_variable_cost_grosz(
                    origin, destination, distance, parameters
                ),
                airport_activity=activity[origin_code] + activity[destination_code],
            )
            key = (origin_code, destination_code)
            routes[key] = route
            market[key] = build_market_data(route, parameters.horizon_slots, parameters)
            outgoing[origin_code].append(route)

    return Problem(
        hub=hub_code,
        airports=airports,
        routes=routes,
        market=market,
        outgoing={
            code: tuple(sorted(edges, key=lambda route: route.destination))
            for code, edges in outgoing.items()
        },
        live_aircraft_states=len(aircraft_states),
        parameters=parameters,
    )
