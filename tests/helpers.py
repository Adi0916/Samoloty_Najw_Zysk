"""Wspólne narzędzia testowe.

Zasada: testy i eksperymenty ZAWSZE podają `aircraft_states`, żeby
`build_problem` nie łączył się z OpenSky (powtarzalność, brak sieci).
"""
import csv
from pathlib import Path

from samoloty_najw_zysk.data_loader import build_problem
from samoloty_najw_zysk.models import Parameters

CSV_HEADER = ["icao_code", "airport_name", "type", "latitude", "longitude"]

# (icao, nazwa, typ, lat, lon)
DEFAULT_AIRPORTS = [
    ("EPWA", "Warsaw", "large_airport", 52.1709, 20.9733),
    ("EPKK", "Krakow", "medium_airport", 50.0777, 19.7848),
    ("EGLL", "Heathrow", "large_airport", 51.47, -0.4543),
]

# Dwa lotniska na równiku, 5 stopni długości geograficznej od siebie.
# Na równiku kąt środkowy = różnica długości, więc dystans da się policzyć "na kartce":
# d = 6371 * radians(5).
EQUATOR_AIRPORTS = [
    ("EQAA", "Equator A", "large_airport", 0.0, 0.0),
    ("EQBB", "Equator B", "large_airport", 0.0, 5.0),
]


def write_airports_csv(path: Path, rows) -> Path:
    path = Path(path)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(CSV_HEADER)
        writer.writerows(rows)
    return path


def make_problem(
    directory: Path,
    rows=None,
    horizon: int = 50,
    hub: str | None = None,
    states=None,
    **parameter_overrides,
):
    """Buduje Problem z tymczasowego CSV i zamrożonych stanów (domyślnie: brak aktywności)."""
    rows = list(DEFAULT_AIRPORTS if rows is None else rows)
    csv_path = write_airports_csv(Path(directory) / "lotniska.csv", rows)
    parameters = Parameters(horizon_slots=horizon, **parameter_overrides)
    return build_problem(
        csv_path,
        hub=hub or rows[0][0],
        parameters=parameters,
        aircraft_states=[] if states is None else states,
    )
