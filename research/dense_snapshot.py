"""Weryfikacja rozszerzonego wycinka z historycznego SQLite. Potrzebna pełna historia Git."""

import argparse
import csv
import random
import sqlite3
import subprocess
from pathlib import Path

from samoloty_najw_zysk.data_loader import _airport_activity
from samoloty_najw_zysk.models import Airport

from .sa_study import DATA, write_csv

BLOB = "cfd8bbe565b7e7acd14030b6b7f0ca885522d333"
SIZES = (100, 200, 500, 1000)
SNAPSHOT = Path(__file__).with_name("dense") / "airports.csv"


def extract():
    raw = subprocess.check_output(["git", "cat-file", "blob", BLOB])
    db = sqlite3.connect(":memory:")
    db.deserialize(raw[:18] + b"\1\1" + raw[20:])
    db.execute("pragma query_only=ON")
    ports = {
        r[0]: Airport(*r)
        for r in db.execute("""
        SELECT icao_code,airport_name,type,latitude,longitude FROM airport
        WHERE type IN ('large_airport','medium_airport') AND length(icao_code)=4
        AND latitude BETWEEN 36 AND 60 AND longitude BETWEEN -9 AND 30
        ORDER BY icao_code""")
    }
    with DATA.open(encoding="utf-8-sig", newline="") as stream:
        first = list(csv.DictReader(stream))
    codes = [r["icao_code"] for r in first]
    codes.extend(
        [
            k
            for k, p in ports.items()
            if p.airport_type == "large_airport" and k not in codes
        ]
    )
    medium = [k for k, p in ports.items() if p.airport_type == "medium_airport"]
    random.Random(42).shuffle(medium)
    codes = (codes + medium)[: max(SIZES)]
    if len(set(codes)) != max(SIZES) or len(
        {(ports[k].latitude, ports[k].longitude) for k in codes}
    ) != len(codes):
        raise ValueError("Brak różnych portów lub współrzędnych")
    states = [
        [None] * 5 + [x, y, None, True]
        for x, y in db.execute("""
        WITH ranked AS (
          SELECT longitude,latitude,on_ground,row_number() OVER (
            PARTITION BY aircraft_id ORDER BY time_pos DESC) AS rn
          FROM location WHERE time_pos >= '2026-11-20T17:07:00+00:00'
          AND time_pos < '2026-11-20T17:08:00+00:00'
        ) SELECT longitude,latitude FROM ranked WHERE rn=1 AND on_ground=1""")
    ]
    db.close()
    counts = {
        n: _airport_activity(states, {k: ports[k] for k in codes[:n]}) for n in SIZES
    }
    if counts[100] != {r["icao_code"]: int(r["ground_count"]) for r in first}:
        raise ValueError("Wynik dla 100 portów różni się od wcześniejszej próby")
    print(len(ports), len(states), {n: sum(c.values()) for n, c in counts.items()})
    return [
        dict(
            icao_code=k,
            airport_name=ports[k].name,
            type=ports[k].airport_type,
            latitude=ports[k].latitude,
            longitude=ports[k].longitude,
            **{f"ground_{n}": counts[n].get(k, "") for n in SIZES},
        )
        for k in codes
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out", type=Path, help="Zapisz nowy wycinek. Domyślnie sprawdza istniejący."
    )
    args = parser.parse_args()
    rows = extract()
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        write_csv(args.out, rows)
    else:
        with SNAPSHOT.open(encoding="utf-8-sig", newline="") as stream:
            if list(csv.DictReader(stream)) != [
                {k: str(v) for k, v in row.items()} for row in rows
            ]:
                raise ValueError("Niezgodne dane archiwalne")
        print("Potwierdzono wszystkie pola wycinka.")
