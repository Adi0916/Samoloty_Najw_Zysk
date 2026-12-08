import csv
import logging
import math
from pathlib import Path
from sql.database import connect_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

DANE_DIR = Path(__file__).resolve().parent.parent / "dane"

# Stałe modelu optymalizacyjnego
MODEL_PARAMS = {
    "capacity": 180,
    "max_range_km": 6150,
    "avg_speed_kmh": 680,
    "fuel_burn_lh": 2400,
    "fuel_price_pln_l": 5.80,
    "slot_duration_h": 0.25,
    "horizon_slots": 2880,
    "fixed_crew_cost_pln": 450000,
}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Oblicza odległość po ortodromie (w km) między dwoma punktami."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _write_csv(rows: list[dict], filename: str, fieldnames: list[str]) -> Path:
    """Pomocniczy zapis listy słowników do pliku CSV w katalogu src/dane/."""
    DANE_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DANE_DIR / filename
    with open(out_path, mode="w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    logging.info(f"Zapisano {len(rows)} wierszy -> {out_path}")
    return out_path


# 1. parametry_ogolne.csv
def get_parametry_ogolne() -> list[dict]:
    """Zwraca parametry konfiguracyjne modelu jako pojedynczy rekord."""
    return [dict(MODEL_PARAMS)]


# 2. lotniska.csv
def get_lotniska(
    hub_icao: str = "EPWA",
    airport_types: tuple[str, ...] = ("large_airport", "medium_airport"),
    limit: int | None = None,
) -> list[dict]:
    """
    Pobiera podzbiór lotnisk L z tabeli `airport` (połączonej z `country`),
    wraz z flagą `is_hub` (1 dla lotniska bazowego l_0, 0 dla pozostałych).
    """
    query = """
        SELECT
            a.icao_code,
            COALESCE(a.airport_name, a.icao_code) AS airport_name,
            COALESCE(a.type, 'Unknown') AS type,
            COALESCE(c.country_name, 'Unknown') AS country_name,
            a.latitude,
            a.longitude
        FROM airport a
        LEFT JOIN country c ON a.country_id = c.country_id
        WHERE a.latitude IS NOT NULL
          AND a.longitude IS NOT NULL
    """
    params = []

    if airport_types:
        placeholders = ", ".join(["?"] * len(airport_types))
        query += f" AND (a.type IN ({placeholders}) OR a.icao_code = ?)"
        params.extend(airport_types)
        params.append(hub_icao)

    query += " ORDER BY CASE WHEN a.icao_code = ? THEN 0 ELSE 1 END, a.icao_code ASC"
    params.append(hub_icao)

    if limit is not None:
        query += " LIMIT ?"
        params.append(int(limit))

    with connect_db() as conn:
        rows = conn.execute(query, params).fetchall()

    return [
        {
            "icao_code": r[0],
            "airport_name": r[1],
            "type": r[2],
            "country_name": r[3],
            "latitude": round(float(r[4]), 6),
            "longitude": round(float(r[5]), 6),
            "is_hub": 1 if r[0] == hub_icao else 0,
        }
        for r in rows
    ]


# 3. trasy.csv
def get_trasy(lotniska: list[dict] | None = None) -> list[dict]:
    """
    Wyznacza dopuszczalne odcinki lotów (a, b) spełniające d_ab <= max_range_km (6150 km).
    Koszty inne niż paliwo O_ab uwzględniają statystyki ruchu z tabeli `flight_data`
    oraz kategorię lotnisk.
    """
    if lotniska is None:
        lotniska = get_lotniska()

    max_range = MODEL_PARAMS["max_range_km"]
    avg_speed = MODEL_PARAMS["avg_speed_kmh"]
    slot_h = MODEL_PARAMS["slot_duration_h"]
    fuel_cost_per_h = MODEL_PARAMS["fuel_burn_lh"] * MODEL_PARAMS["fuel_price_pln_l"]  # 13920.0 PLN/h

    # Pobranie historycznej liczby lotów na parach lotnisk z SQLite do kalibracji O_ab i popytu
    with connect_db() as conn:
        hist_rows = conn.execute("""
            SELECT departure_airport_id, arrival_airport_id, COUNT(*) AS cnt
            FROM flight_data
            WHERE departure_airport_id IS NOT NULL AND arrival_airport_id IS NOT NULL
            GROUP BY departure_airport_id, arrival_airport_id
        """).fetchall()

    route_counts = {(r[0], r[1]): r[2] for r in hist_rows}
    trasy = []

    for orig in lotniska:
        for dest in lotniska:
            if orig["icao_code"] == dest["icao_code"]:
                continue

            dist_km = _haversine_km(
                orig["latitude"], orig["longitude"],
                dest["latitude"], dest["longitude"],
            )
            if dist_km > max_range or dist_km <= 0:
                continue

            flight_time_h = dist_km / avg_speed
            flight_time_slots = max(1, math.ceil(flight_time_h / slot_h))
            fuel_cost = fuel_cost_per_h * flight_time_h

            # Opłaty lotniskowe i handlingowe O_ab (wyższe dla dużych hubów i dłuższych tras)
            apt_fee = 4500.0 if dest["type"] == "large_airport" else 2800.0
            hist_factor = 1.0 + min(0.25, route_counts.get((orig["icao_code"], dest["icao_code"]), 0) * 0.01)
            other_op_cost = (apt_fee + 1200.0 * flight_time_h) * hist_factor

            trasy.append({
                "origin_icao": orig["icao_code"],
                "dest_icao": dest["icao_code"],
                "distance_km": round(dist_km, 2),
                "flight_time_h": round(flight_time_h, 4),
                "flight_time_slots": flight_time_slots,
                "fuel_cost": round(fuel_cost, 2),
                "other_op_cost": round(other_op_cost, 2),
            })

    return trasy


# 4. sloty.csv
def get_sloty() -> list[dict]:
    """
    Generuje słownik horyzontu czasowego dla s in {0, ..., 2879} (30 dni po 96 slotów 15-min).
    """
    horizon = MODEL_PARAMS["horizon_slots"]
    slot_h = MODEL_PARAMS["slot_duration_h"]
    sloty = []

    for s in range(horizon):
        time_h = s * slot_h
        day = (s // 96) + 1                 # 1 .. 30
        day_of_week = ((s // 96) % 7) + 1   # 1 .. 7 (1 = poniedziałek, 7 = niedziela)
        slot_in_day = s % 96
        hour = slot_in_day // 4
        minute = (slot_in_day % 4) * 15

        sloty.append({
            "slot_id": s,
            "time_h": round(time_h, 2),
            "day": day,
            "day_of_week": day_of_week,
            "hour_of_day": f"{hour:02d}:{minute:02d}",
        })

    return sloty


# 5. popyt_i_ceny.csv
def get_popyt_i_ceny(
    trasy: list[dict] | None = None,
    sloty: list[dict] | None = None,
) -> list[dict]:
    """
    Generuje dane rynkowe (prognozowany popyt n_{ab,s} oraz cenę biletu p_{ab,s})
    dla każdej pary (a, b) i każdego slotu s.
    """
    if trasy is None:
        trasy = get_trasy()
    if sloty is None:
        sloty = get_sloty()

    # Pobranie historycznej aktywności tras z bazy SQLite
    with connect_db() as conn:
        hist_rows = conn.execute("""
            SELECT departure_airport_id, arrival_airport_id, COUNT(*) AS cnt
            FROM flight_data
            WHERE departure_airport_id IS NOT NULL AND arrival_airport_id IS NOT NULL
            GROUP BY departure_airport_id, arrival_airport_id
        """).fetchall()
    hist_map = {(r[0], r[1]): r[2] for r in hist_rows}

    # Wstępne wyliczenie mnożników czasowych dla slotów (szczyt poranny 06-09 i popołudniowy 16-20)
    slot_factors = []
    for sl in sloty:
        hour = int(sl["hour_of_day"][:2])
        dow = sl["day_of_week"]

        if 6 <= hour <= 9 or 16 <= hour <= 20:
            tod_mult = 1.35
        elif 10 <= hour <= 15:
            tod_mult = 1.05
        elif 21 <= hour <= 23:
            tod_mult = 0.70
        else:
            tod_mult = 0.25  # noc (00:00 - 05:45)

        dow_mult = 1.15 if dow in (1, 5, 7) else 0.95
        slot_factors.append((sl["slot_id"], tod_mult * dow_mult))

    wynik = []
    for tr in trasy:
        orig = tr["origin_icao"]
        dest = tr["dest_icao"]
        dist = tr["distance_km"]

        # Popyt bazowy na slot z uwzględnieniem historii w bazie
        hist_bonus = min(60, hist_map.get((orig, dest), 0) * 3)
        base_demand = 95 + hist_bonus

        # Cena bazowa biletu zależna od dystansu (PLN)
        base_price = 220.0 + 0.42 * dist

        for slot_id, mult in slot_factors:
            demand = max(0, int(round(base_demand * mult)))
            ticket_price = round(base_price * (0.85 + 0.20 * mult), 2)

            wynik.append({
                "origin_icao": orig,
                "dest_icao": dest,
                "slot_id": slot_id,
                "demand": demand,
                "ticket_price": ticket_price,
            })

    return wynik


# 6. potencjalny_zysk.csv
def get_potencjalny_zysk(
    trasy: list[dict] | None = None,
    popyt_i_ceny: list[dict] | None = None,
) -> list[dict]:
    """
    Przelicza potencjalny zysk operacyjny lotu w każdym slocie:
    q = min(180, n_{ab,s}), revenue = q * p_{ab,s},
    variable_cost = fuel_cost + O_{ab}, slot_profit = revenue - variable_cost.
    """
    if trasy is None:
        trasy = get_trasy()
    if popyt_i_ceny is None:
        popyt_i_ceny = get_popyt_i_ceny(trasy=trasy)

    capacity = MODEL_PARAMS["capacity"]
    cost_by_route = {
        (t["origin_icao"], t["dest_icao"]): round(t["fuel_cost"] + t["other_op_cost"], 2)
        for t in trasy
    }

    wynik = []
    for row in popyt_i_ceny:
        key = (row["origin_icao"], row["dest_icao"])
        var_cost = cost_by_route.get(key, 0.0)
        served_pax = min(capacity, row["demand"])
        revenue = round(served_pax * row["ticket_price"], 2)
        slot_profit = round(revenue - var_cost, 2)

        wynik.append({
            "origin_icao": row["origin_icao"],
            "dest_icao": row["dest_icao"],
            "slot_id": row["slot_id"],
            "served_pax": served_pax,
            "revenue": revenue,
            "variable_cost": var_cost,
            "slot_profit": slot_profit,
        })

    return wynik


def export_all_model_csvs(
    hub_icao: str = "EPWA",
    airport_limit: int | None = 15,
    include_potential_profit: bool = True,
) -> dict[str, Path]:
    """
    Generuje i zapisuje komplet plików .csv modelu w katalogu `src/dane/`.
    Uwaga: przy 2880 slotach liczba wierszy w popyt_i_ceny.csv wynosi |E| * 2880,
    dlatego domyślnie `airport_limit=15` utrzymuje rozsądny rozmiar plików CSV.
    """
    parametry = get_parametry_ogolne()
    lotniska = get_lotniska(hub_icao=hub_icao, limit=airport_limit)
    trasy = get_trasy(lotniska=lotniska)
    sloty = get_sloty()
    popyt = get_popyt_i_ceny(trasy=trasy, sloty=sloty)

    saved = {
        "parametry_ogolne": _write_csv(
            parametry,
            "parametry_ogolne.csv",
            [
                "capacity",
                "max_range_km",
                "avg_speed_kmh",
                "fuel_burn_lh",
                "fuel_price_pln_l",
                "slot_duration_h",
                "horizon_slots",
                "fixed_crew_cost_pln",
            ],
        ),
        "lotniska": _write_csv(
            lotniska,
            "lotniska.csv",
            ["icao_code", "airport_name", "type", "country_name", "latitude", "longitude", "is_hub"],
        ),
        "trasy": _write_csv(
            trasy,
            "trasy.csv",
            [
                "origin_icao",
                "dest_icao",
                "distance_km",
                "flight_time_h",
                "flight_time_slots",
                "fuel_cost",
                "other_op_cost",
            ],
        ),
        "sloty": _write_csv(
            sloty,
            "sloty.csv",
            ["slot_id", "time_h", "day", "day_of_week", "hour_of_day"],
        ),
        "popyt_i_ceny": _write_csv(
            popyt,
            "popyt_i_ceny.csv",
            ["origin_icao", "dest_icao", "slot_id", "demand", "ticket_price"],
        ),
    }

    if include_potential_profit:
        zysk = get_potencjalny_zysk(trasy=trasy, popyt_i_ceny=popyt)
        saved["potencjalny_zysk"] = _write_csv(
            zysk,
            "potencjalny_zysk.csv",
            ["origin_icao", "dest_icao", "slot_id", "served_pax", "revenue", "variable_cost", "slot_profit"],
        )

    return saved


if __name__ == "__main__":
    export_all_model_csvs(hub_icao="EPWA", airport_limit=15, include_potential_profit=True)