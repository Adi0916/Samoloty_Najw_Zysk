"""Opcjonalna kontrola pochodzenia CSV. Wymaga pełnego repozytorium i kopii bazy w historii.
Uruchom z katalogu repozytorium przez python -m research.check_snapshot.
"""

import csv
import sqlite3
import subprocess

from samoloty_najw_zysk.data_loader import _airport_activity
from samoloty_najw_zysk.models import Airport

from .sa_study import DATA

db = sqlite3.connect(":memory:")
raw = subprocess.check_output(
    ["git", "cat-file", "blob", "cfd8bbe565b7e7acd14030b6b7f0ca885522d333"]
)
# Zmień tryb nagłówka WAL tylko w prywatnej kopii w pamięci.
db.deserialize(raw[:18] + b"\1\1" + raw[20:])
db.execute("pragma query_only=ON")


def query(s):
    return db.execute(s).fetchall()


codes = ("EPWA", "EPKK", "EGLL", "EDDF", "EHAM", "LFPG", "LIRF", "LEMD", "LOWW", "EKCH")
region = query(
    "select icao_code,airport_name,type,latitude,longitude from airport where type='large_airport' and latitude between 36 and 60 and longitude between -9 and 30 order by icao_code"
)
known = {row[0]: Airport(*row) for row in region}
ports = {c: known[c] for c in list(codes) + [c for c in known if c not in codes][:90]}
states = query(
    """with ranked as (select longitude,latitude,on_ground,row_number() over(partition by aircraft_id order by time_pos desc) as rn from location where time_pos>='2026-11-20T17:07:00+00:00' and time_pos<'2026-11-20T17:08:00+00:00') select longitude,latitude,on_ground from ranked where rn=1 and on_ground=1"""
)
activity = _airport_activity(
    [[None] * 5 + list(row[:2]) + [None, 1] for row in states], ports
)
print(len(states), sum(activity.values()), list(activity.items())[:10])
for n in (3, 5, 10, 100):
    sub = {c: ports[c] for c in list(ports)[:n]}
    assert _airport_activity(
        [[None] * 5 + list(row[:2]) + [None, 1] for row in states], sub
    ) == {k: activity[k] for k in sub}
with DATA.open(encoding="utf-8-sig", newline="") as stream:
    rows = list(csv.DictReader(stream))
expected = [
    [c, p.name, p.airport_type, str(p.latitude), str(p.longitude), str(activity[c])]
    for c, p in ports.items()
]
if [list(r.values()) for r in rows] != expected:
    raise RuntimeError("Niezgodność z historyczną bazą OpenSky.")
print("Potwierdzono wszystkie pola 100 lotnisk i aktywność w podzbiorach.")
