import csv
import logging
import math
from pathlib import Path
from sql.database import connect_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

DANE_DIR = Path(__file__).resolve().parent.parent / "dane"

# Stałe modelu optymalizacyjnego (Airbus A320-214, horyzont 30 dni = 2880 slotów x 0.25 h)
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

PARAMETRY_HEADERS = [
    "capacity",
    "max_range_km",
    "avg_speed_kmh",
    "fuel_burn_lh",
    "fuel_price_pln_l",
    "slot_duration_h",
    "horizon_slots",
    "fixed_crew_cost_pln",
]
LOTNISKA_HEADERS = [
    "icao_code",
    "airport_name",
    "type",
    "country_name",
    "latitude",
    "longitude",
    "is_hub",
]
TRASY_HEADERS = [
    "origin_icao",
    "dest_icao",
    "distance_km",
    "flight_time_h",
    "flight_time_slots",
    "fuel_cost",
    "other_op_cost",
]
SLOTY_HEADERS = ["slot_id", "time_h", "day", "day_of_week", "hour_of_day"]
POPYT_HEADERS = ["origin_icao", "dest_icao", "slot_id", "demand", "ticket_price"]
ZYSK_HEADERS = [
    "origin_icao",
    "dest_icao",
    "slot_id",
    "served_pax",
    "revenue",
    "variable_cost",
    "slot_profit",
]


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Oblicza odległość po ortodromie (w km) pomiędzy dwoma punktami."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _get_historical_route_counts() -> dict[tuple[str, str], int]:
    """Pobiera z bazy liczbę historycznych lotów dla par (wylot, przylot)."""
    with connect_db() as conn:
        hist_rows = conn.execute("""
            SELECT UPPER(TRIM(departure_airport_id)), UPPER(TRIM(arrival_airport_id)), COUNT(*)
            FROM flight_data
            WHERE departure_airport_id IS NOT NULL
              AND arrival_airport_id IS NOT NULL
              AND TRIM(departure_airport_id) != ''
              AND TRIM(arrival_airport_id) != ''
            GROUP BY 1, 2
        """).fetchall()
    return {(r[0], r[1]): int(r[2]) for r in hist_rows}


def _write_csv(rows: list[dict], filename: str, fieldnames: list[str]) -> Path:
    """Zapisuje listę słowników do pliku CSV w katalogu src/dane/."""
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
    """Zwraca parametry konfiguracyjne modelu."""
    return [dict(MODEL_PARAMS)]


# 2. lotniska.csv
def get_lotniska(
    hub_icao: str = "EPWA",
    airport_types: tuple[str, ...] = ("large_airport", "medium_airport"),
    icao_filter: list[str] | None = None,
    limit: int | None = None,
) -> list[dict]:
    """
    Zwraca przefiltrowany podzbiór lotnisk L z tabeli `airport` (połączonej z `country`)
    wraz z flagą `is_hub` (1 dla bazy l_0, 0 dla pozostałych lotnisk).
    """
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
    """
    params: list = []

    if icao_filter:
        normalized = [code.strip().upper() for code in icao_filter if code and code.strip()]
        if hub_code not in normalized:
            normalized.append(hub_code)
        placeholders = ", ".join(["?"] * len(normalized))
        query += f" AND UPPER(TRIM(a.icao_code)) IN ({placeholders})"
        params.extend(normalized)
    elif airport_types:
        placeholders = ", ".join(["?"] * len(airport_types))
        query += f" AND (a.type IN ({placeholders}) OR UPPER(TRIM(a.icao_code)) = ?)"
        params.extend(airport_types)
        params.append(hub_code)

    query += " ORDER BY CASE WHEN UPPER(TRIM(a.icao_code)) = ? THEN 0 ELSE 1 END, RANDOM()"
    params.append(hub_code)

    if limit is not None:
        query += " LIMIT ?"
        params.append(int(limit))

    with connect_db() as conn:
        rows = conn.execute(query, params).fetchall()

    lotniska = []
    for r in rows:
        icao = str(r[0]).strip().upper()
        lat = float(r[4])
        lon = float(r[5])
        if math.isnan(lat) or math.isnan(lon):
            continue
        lotniska.append({
            "icao_code": icao,
            "airport_name": str(r[1]).strip(),
            "type": str(r[2]).strip(),
            "country_name": str(r[3]).strip(),
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "is_hub": 1 if icao == hub_code else 0,
        })

    return lotniska


# 3. trasy.csv
def get_trasy(
    lotniska: list[dict] | None = None,
    hist_counts: dict[tuple[str, str], int] | None = None,
) -> list[dict]:
    """
    Wyznacza dopuszczalne odcinki lotów (a, b) spełniające d_ab <= max_range_km (6150 km).
    """
    if lotniska is None:
        lotniska = get_lotniska()
    if hist_counts is None:
        hist_counts = _get_historical_route_counts()

    max_range = float(MODEL_PARAMS["max_range_km"])
    avg_speed = float(MODEL_PARAMS["avg_speed_kmh"])
    slot_h = float(MODEL_PARAMS["slot_duration_h"])
    fuel_rate_pln_h = float(MODEL_PARAMS["fuel_burn_lh"]) * float(MODEL_PARAMS["fuel_price_pln_l"])  # 13920.0

    trasy: list[dict] = []

    for orig in lotniska:
        o_code = orig["icao_code"]
        o_lat = orig["latitude"]
        o_lon = orig["longitude"]

        for dest in lotniska:
            d_code = dest["icao_code"]
            if o_code == d_code:
                continue

            dist_km = _haversine_km(o_lat, o_lon, dest["latitude"], dest["longitude"])
            if dist_km <= 0.0 or dist_km > max_range:
                continue

            flight_time_h = dist_km / avg_speed
            flight_time_slots = max(1, math.ceil(flight_time_h / slot_h))
            fuel_cost = fuel_rate_pln_h * flight_time_h

            dest_base_fee = 4500.0 if dest["type"] == "large_airport" else 2800.0
            route_hist = hist_counts.get((o_code, d_code), 0)
            hist_mult = 1.0 + min(0.25, route_hist * 0.01)
            other_op_cost = (dest_base_fee + 1200.0 * flight_time_h) * hist_mult

            trasy.append({
                "origin_icao": o_code,
                "dest_icao": d_code,
                "distance_km": round(dist_km, 2),
                "flight_time_h": round(flight_time_h, 4),
                "flight_time_slots": int(flight_time_slots),
                "fuel_cost": round(fuel_cost, 2),
                "other_op_cost": round(other_op_cost, 2),
            })

    return trasy


# 4. sloty.csv
def get_sloty() -> list[dict]:
    """
    Generuje słownik horyzontu czasowego dla s in {0, ..., 2879} (30 dni x 96 slotów po 0.25 h).
    """
    horizon = int(MODEL_PARAMS["horizon_slots"])
    slot_h = float(MODEL_PARAMS["slot_duration_h"])
    sloty: list[dict] = []

    for s in range(horizon):
        time_h = s * slot_h
        day = (s // 96) + 1
        day_of_week = ((s // 96) % 7) + 1
        slot_in_day = s % 96
        hour = slot_in_day // 4
        minute = (slot_in_day % 4) * 15

        sloty.append({
            "slot_id": int(s),
            "time_h": round(time_h, 2),
            "day": int(day),
            "day_of_week": int(day_of_week),
            "hour_of_day": f"{hour:02d}:{minute:02d}",
        })

    return sloty


def _build_slot_multipliers(sloty: list[dict]) -> list[tuple[int, float]]:
    """Wylicza raz mnożniki popytu/ceny dla każdego slotu."""
    slot_multipliers: list[tuple[int, float]] = []
    for sl in sloty:
        s_id = int(sl["slot_id"])
        hour = int(str(sl["hour_of_day"]).split(":")[0])
        dow = int(sl["day_of_week"])

        if 6 <= hour <= 9 or 16 <= hour <= 20:
            tod_mult = 1.35
        elif 10 <= hour <= 15:
            tod_mult = 1.05
        elif 21 <= hour <= 23:
            tod_mult = 0.70
        else:
            tod_mult = 0.25

        dow_mult = 1.15 if dow in (1, 5, 7) else 0.95
        slot_multipliers.append((s_id, tod_mult * dow_mult))
    return slot_multipliers


# 5 & 6. Strumieniowe generatory (bez trzymania milionów wierszy w RAM)
def iter_popyt_i_ceny(
    trasy: list[dict] | None = None,
    sloty: list[dict] | None = None,
    hist_map: dict[tuple[str, str], int] | None = None,
):
    """Strumieniowo zwraca krotki (origin_icao, dest_icao, slot_id, demand, ticket_price)."""
    if trasy is None:
        trasy = get_trasy()
    if sloty is None:
        sloty = get_sloty()
    if hist_map is None:
        hist_map = _get_historical_route_counts()

    slot_multipliers = _build_slot_multipliers(sloty)

    for tr in trasy:
        orig = tr["origin_icao"]
        dest = tr["dest_icao"]
        dist = float(tr["distance_km"])

        hist_bonus = min(60, hist_map.get((orig, dest), 0) * 3)
        base_demand = 95.0 + hist_bonus
        base_ticket_price = 220.0 + 0.42 * dist

        for s_id, mult in slot_multipliers:
            demand = max(0, int(round(base_demand * mult)))
            ticket_price = round(base_ticket_price * (0.85 + 0.20 * mult), 2)
            yield (orig, dest, s_id, demand, ticket_price)


def get_popyt_i_ceny(
    trasy: list[dict] | None = None,
    sloty: list[dict] | None = None,
) -> list[dict]:
    """Zachowane dla kompatybilności (dla dużych zbiorów używaj export_model_dataset)."""
    return [
        dict(zip(POPYT_HEADERS, row))
        for row in iter_popyt_i_ceny(trasy=trasy, sloty=sloty)
    ]


def get_potencjalny_zysk(
    trasy: list[dict] | None = None,
    popyt_i_ceny: list[dict] | None = None,
) -> list[dict]:
    """Zachowane dla kompatybilności (dla dużych zbiorów używaj export_model_dataset)."""
    if trasy is None:
        trasy = get_trasy()
    if popyt_i_ceny is None:
        popyt_i_ceny = get_popyt_i_ceny(trasy=trasy)

    capacity = int(MODEL_PARAMS["capacity"])
    var_cost_by_route = {
        (t["origin_icao"], t["dest_icao"]): round(float(t["fuel_cost"]) + float(t["other_op_cost"]), 2)
        for t in trasy
    }

    zysk_rows: list[dict] = []
    for row in popyt_i_ceny:
        route_key = (row["origin_icao"], row["dest_icao"])
        var_cost = var_cost_by_route.get(route_key, 0.0)
        served_pax = min(capacity, int(row["demand"]))
        revenue = round(served_pax * float(row["ticket_price"]), 2)
        slot_profit = round(revenue - var_cost, 2)

        zysk_rows.append({
            "origin_icao": row["origin_icao"],
            "dest_icao": row["dest_icao"],
            "slot_id": int(row["slot_id"]),
            "served_pax": served_pax,
            "revenue": revenue,
            "variable_cost": var_cost,
            "slot_profit": slot_profit,
        })

    return zysk_rows


def validate_base_inputs(lotniska: list[dict], trasy: list[dict], sloty: list[dict]) -> None:
    """Weryfikuje klucze lotnisk/slotów oraz ograniczenie zasięgu <= 6150 km."""
    valid_icaos = {row["icao_code"] for row in lotniska}
    max_range = float(MODEL_PARAMS["max_range_km"])

    for tr in trasy:
        if tr["origin_icao"] not in valid_icaos or tr["dest_icao"] not in valid_icaos:
            raise ValueError(f"Niespójny klucz lotniska na trasie: {tr['origin_icao']} -> {tr['dest_icao']}")
        if float(tr["distance_km"]) > max_range:
            raise ValueError(f"Trasa przekracza zasięg {max_range} km: {tr}")

    expected_slots = list(range(int(MODEL_PARAMS["horizon_slots"])))
    actual_slots = [int(sl["slot_id"]) for sl in sloty]
    if actual_slots != expected_slots:
        raise ValueError("Niespójny zakres slot_id w sloty.csv.")


def export_model_dataset(
    hub_icao: str = "EPWA",
    icao_filter: list[str] | None = None,
    airport_limit: int | None = 100,
) -> dict[str, Path]:
    """
    Generuje komplet plików .csv (w tym zawsze `potencjalny_zysk.csv`) w katalogu `src/dane/`
    z niskim narzutem pamięci RAM: zapisuje `popyt_i_ceny.csv` oraz `potencjalny_zysk.csv`
    strumieniowo w jednym przebiegu.
    """
    DANE_DIR.mkdir(parents=True, exist_ok=True)
    hist_counts = _get_historical_route_counts()

    parametry = get_parametry_ogolne()
    lotniska = get_lotniska(hub_icao=hub_icao, icao_filter=icao_filter, limit=airport_limit)
    trasy = get_trasy(lotniska=lotniska, hist_counts=hist_counts)
    sloty = get_sloty()

    validate_base_inputs(lotniska=lotniska, trasy=trasy, sloty=sloty)

    outputs: dict[str, Path] = {
        "parametry_ogolne": _write_csv(parametry, "parametry_ogolne.csv", PARAMETRY_HEADERS),
        "lotniska": _write_csv(lotniska, "lotniska.csv", LOTNISKA_HEADERS),
        "trasy": _write_csv(trasy, "trasy.csv", TRASY_HEADERS),
        "sloty": _write_csv(sloty, "sloty.csv", SLOTY_HEADERS),
    }

    popyt_path = DANE_DIR / "popyt_i_ceny.csv"
    zysk_path = DANE_DIR / "potencjalny_zysk.csv"
    capacity = int(MODEL_PARAMS["capacity"])
    slot_multipliers = _build_slot_multipliers(sloty)

    expected_total = len(trasy) * len(slot_multipliers)
    written_total = 0

    with (
        open(popyt_path, mode="w", newline="", encoding="utf-8-sig") as f_popyt,
        open(zysk_path, mode="w", newline="", encoding="utf-8-sig") as f_zysk,
    ):
        w_popyt = csv.writer(f_popyt, delimiter=";")
        w_zysk = csv.writer(f_zysk, delimiter=";")

        w_popyt.writerow(POPYT_HEADERS)
        w_zysk.writerow(ZYSK_HEADERS)

        for tr in trasy:
            orig = tr["origin_icao"]
            dest = tr["dest_icao"]
            dist = float(tr["distance_km"])
            var_cost = round(float(tr["fuel_cost"]) + float(tr["other_op_cost"]), 2)

            hist_bonus = min(60, hist_counts.get((orig, dest), 0) * 3)
            base_demand = 95.0 + hist_bonus
            base_ticket_price = 220.0 + 0.42 * dist

            for s_id, mult in slot_multipliers:
                demand = max(0, int(round(base_demand * mult)))
                ticket_price = round(base_ticket_price * (0.85 + 0.20 * mult), 2)

                if math.isnan(ticket_price):
                    raise ValueError(f"Wykryto NaN w ticket_price dla {(orig, dest, s_id)}")

                w_popyt.writerow((orig, dest, s_id, demand, ticket_price))
                written_total += 1

                served_pax = min(capacity, demand)
                revenue = round(served_pax * ticket_price, 2)
                slot_profit = round(revenue - var_cost, 2)
                w_zysk.writerow((orig, dest, s_id, served_pax, revenue, var_cost, slot_profit))

    if written_total != expected_total:
        raise ValueError(
            f"Niekompletny zbiór kombinacji (a, b, s): zapisano {written_total}, oczekiwano {expected_total}."
        )

    logging.info(f"Zapisano {written_total} wierszy -> {popyt_path}")
    logging.info(f"Zapisano {written_total} wierszy -> {zysk_path}")

    outputs["popyt_i_ceny"] = popyt_path
    outputs["potencjalny_zysk"] = zysk_path

    logging.info("Walidacja i eksport danych wejściowych zakończone sukcesem.")
    return outputs

if __name__ == "__main__":
    export_model_dataset(hub_icao="EPWA", airport_limit=100)