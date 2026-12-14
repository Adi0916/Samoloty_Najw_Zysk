import logging

import requests


BASE_URL = "https://opensky-network.org/api"
LOGGER = logging.getLogger(__name__)


def fetch_states(
    bbox: tuple[float, float, float, float] | None = None,
) -> dict[str, object]:
    params = {}
    if bbox is not None:
        params = {
            "lamin": bbox[0],
            "lomin": bbox[1],
            "lamax": bbox[2],
            "lomax": bbox[3],
        }

    response = requests.get(
        f"{BASE_URL}/states/all",
        params=params,
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("OpenSky zwróciło nieprawidłową odpowiedź ze stanami.")
    return payload


def fetch_current_states() -> list[list[object]]:
    payload = fetch_states()
    states = payload.get("states")
    if states is None:
        return []
    if not isinstance(states, list) or any(
        not isinstance(state, list) for state in states
    ):
        raise ValueError("OpenSky zwróciło nieprawidłową listę stanów samolotów.")
    return states


def fetch_all_flights(begin_ts: int, end_ts: int) -> list[dict]:
    response = requests.get(
        f"{BASE_URL}/flights/all",
        params={"begin": int(begin_ts), "end": int(end_ts)},
        timeout=20,
    )

    if response.status_code == 404:
        LOGGER.info("Brak lotów w przedziale %s–%s.", begin_ts, end_ts)
        return []
    response.raise_for_status()

    flights = response.json()
    if not isinstance(flights, list) or any(
        not isinstance(flight, dict) for flight in flights
    ):
        raise ValueError("OpenSky zwróciło nieprawidłową listę lotów.")
    return flights


