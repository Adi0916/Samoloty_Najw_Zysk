import csv
import logging
import math
from pathlib import Path

from sql.database import connect_db


LOGGER = logging.getLogger(__name__)
DANE_DIR = Path(__file__).resolve().parent.parent / "dane"
LOTNISKA_HEADERS = [
    "icao_code",
    "airport_name",
    "type",
    "country_name",
    "latitude",
    "longitude",
]


def get_lotniska(hub_icao: str = "EPWA", limit: int | None = 10) -> list[dict]:
    """Wybiera losowe, unikatowe lotniska i zwraca je posortowane alfabetycznie."""
    hub_code = hub_icao.strip().upper()
    query = """
        SELECT
            a.icao_code,
            COALESCE(NULLIF(TRIM(a.airport_name), ''), a.icao_code) AS airport_name,
            COALESCE(NULLIF(TRIM(a.type), ''), 'Unknown') AS type,
            COALESCE(NULLIF(TRIM(c.country_name), ''), 'Unknown') AS country_name,
            a.latitude,
            a.longitude
        FROM airport a
        LEFT JOIN country c ON a.country_id = c.country_id
        WHERE a.icao_code IS NOT NULL
          AND TRIM(a.icao_code) != ''
          AND a.latitude IS NOT NULL
          AND a.longitude IS NOT NULL
          AND (a.type IN ('large_airport', 'medium_airport')
               OR UPPER(TRIM(a.icao_code)) = ?)
        ORDER BY CASE WHEN UPPER(TRIM(a.icao_code)) = ? THEN 0 ELSE 1 END, RANDOM()
    """
    params: list[str | int] = [hub_code, hub_code]
    if limit is not None:
        query += " LIMIT ?"
        params.append(int(limit))

    with connect_db() as conn:
        rows = conn.execute(query, params).fetchall()

    airports_by_code = {}
    for row in rows:
        icao_code = str(row[0]).strip().upper()
        if not icao_code or icao_code in airports_by_code:
            continue

        latitude = float(row[4])
        longitude = float(row[5])
        if math.isnan(latitude) or math.isnan(longitude):
            continue

        airports_by_code[icao_code] = {
            "icao_code": icao_code,
            "airport_name": str(row[1]).strip(),
            "type": str(row[2]).strip(),
            "country_name": str(row[3]).strip(),
            "latitude": round(latitude, 6),
            "longitude": round(longitude, 6),
        }

    return sorted(
        airports_by_code.values(),
        key=lambda airport: (airport["airport_name"].casefold(), airport["icao_code"]),
    )


def export_airports_csv(hub_icao: str = "EPWA", airport_limit: int | None = 10) -> Path:
    """Zapisuje surowe dane lotnisk do `src/dane/lotniska.csv`."""
    airports = get_lotniska(hub_icao=hub_icao, limit=airport_limit)
    DANE_DIR.mkdir(parents=True, exist_ok=True)
    output_path = DANE_DIR / "lotniska.csv"

    with output_path.open(mode="w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=LOTNISKA_HEADERS)
        writer.writeheader()
        writer.writerows(airports)

    LOGGER.info("Zapisano %s lotnisk -> %s", len(airports), output_path)
    return output_path


if __name__ == "__main__":
    export_airports_csv()
