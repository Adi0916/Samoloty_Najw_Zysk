"""Kontrola danych dużych grafów i wszystkich udostępnionych planów bez NumPy."""

import csv
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import pytest

from samoloty_najw_zysk import calculations as calc
from samoloty_najw_zysk.data_loader import _read_airports
from samoloty_najw_zysk.models import Parameters

FOLDER = Path(__file__).resolve().parents[1] / "research" / "dense"


def rows(name):
    with (FOLDER / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


@pytest.mark.parametrize("n", [100, 200, 500, 1000])
def test_dense_networks(n):
    ports = rows("airports.csv")[:n]
    assert len(ports) == len({r["icao_code"] for r in ports}) == n
    assert len({(r["latitude"], r["longitude"]) for r in ports}) == n
    assert "EPWA" in {r["icao_code"] for r in ports}
    stats = [r for r in rows("info.csv") if int(r["airports"]) == n]
    assert {int(r["days"]) for r in stats} == {1, 7, 30}
    for r in stats:
        assert int(r["routes"]) == n * (n - 1)
        assert 0 < float(r["max_km"]) <= Parameters.maximum_range_km
        assert int(r["states"]) == sum(int(k[f"ground_{n}"]) for k in ports)
        assert int(r["slots"]) == 96 * int(r["days"])
        assert int(r["periods"]) == (4 if r["days"] == "1" else 8)


@pytest.mark.parametrize("large", [False, True])
def test_dense_statistics(large):
    def records(kind):
        return rows(f"extra/{kind}-1000x30.csv" if large else f"{kind}.csv")

    raw = records("raw")
    groups = defaultdict(list)
    info = {r["case"]: r for r in records("info")}
    assert len(raw) == (150 if large else 2400)
    for r in raw:
        groups[r["case"], r["start"], r["variant"]].append(r)
        ref = info[r["case"]]
        assert int(r["attempts"]) == (4800 if large else 1200)
        value = int(r["profit_grosz"])
        assert (
            int(r["dp_grosz"])
            == int(ref["dp_grosz"])
            >= value
            >= int(r["initial_grosz"])
            >= 0
        )
        assert float(r["gap_pct"]) == pytest.approx(
            100 * (1 - value / int(ref["dp_grosz"])), abs=1e-8
        )
        if r["method"] == "sa":
            assert int(r["attempts"]) == sum(
                int(r[k]) for k in ("invalid", "unchanged", "improved", "tied", "worse")
            )
            assert 0 <= int(r["accepted_worse"]) <= int(r["worse"])
    assert len(groups) == len(records("summary")) == (5 if large else 80)
    for agg in records("summary"):
        group = groups[agg["case"], agg["start"], agg["variant"]]
        assert sorted(int(r["seed"]) for r in group) == list(range(30, 60))
        assert median(int(r["profit_grosz"]) for r in group) / 100 == pytest.approx(
            float(agg["median_pln"]), abs=1e-6
        )
        assert median(float(r["gap_pct"]) for r in group) == pytest.approx(
            float(agg["median_gap"]), abs=1e-6
        )
        assert int(agg["better_than_start"]) == sum(
            int(r["profit_grosz"]) > int(r["initial_grosz"]) for r in group
        )
    if large:
        assert info["1000x30"]["dp_grosz"] == next(
            r["dp_grosz"] for r in rows("info.csv") if r["case"] == "1000x30"
        )


@pytest.mark.parametrize("large", [False, True])
def test_published_routes_from_coordinates(large):
    def records(kind):
        return rows(f"extra/{kind}-1000x30.csv" if large else f"{kind}.csv")

    info = {r["case"]: r for r in records("info")}
    expected = {
        (r["case"], r["start"], r["variant"]): int(r["profit_grosz"])
        for r in records("raw")
        if r["seed"] == "30"
    }
    for case, data in info.items():
        expected[case, "", "DP"] = int(data["dp_grosz"])
        expected[case, "profit_time", "start"] = int(data["start_grosz"])
    ports = _read_airports(FOLDER / "airports.csv")
    raw = {r["icao_code"]: r for r in rows("airports.csv")}
    grouped = defaultdict(list)
    for leg in records("plans"):
        grouped[leg["case"], leg["start"], leg["variant"]].append(leg)
    assert grouped.keys() == expected.keys()
    for key, legs in grouped.items():
        n, days = map(int, key[0].split("x"))
        p = Parameters(horizon_slots=96 * days)
        last, ready, total = "EPWA", 0, 0
        for i, r in enumerate(legs, 1):
            a, b = r["origin"], r["destination"]
            t, end = int(r["departure"]), int(r["arrival"])
            assert a == last and a != b and ready <= t and int(r["leg"]) == i
            distance = calc.great_circle_distance_km(ports[a], ports[b])
            assert 0 < distance <= p.maximum_range_km
            assert end == t + calc.flight_duration_slots(distance, p) <= p.horizon_slots
            cost = calc.route_variable_cost_grosz(ports[a], ports[b], distance, p)
            m = calc.market_multiplier(t)
            count = sum(int(raw[k][f"ground_{n}"]) for k in (a, b))
            demand = round((95 + min(60, count)) * m)
            price = round((220 + 0.42 * round(distance, 2)) * (0.85 + 0.20 * m) * 100)
            assert (
                int(r["profit_grosz"])
                == min(p.aircraft_capacity, demand) * price - cost
            )
            total += int(r["profit_grosz"])
            last, ready = b, end + p.turnaround_slots
        assert last == "EPWA" and total == expected[key]


def test_pairs_and_previous_campaign():
    results = rows("raw.csv")
    profits = {
        (r["case"], r["start"], r["variant"], r["seed"]): int(r["profit_grosz"])
        for r in results
    }
    for row in rows("pairs.csv"):
        key = row["case"], row["start"]
        counts = Counter()
        for seed in range(30, 60):
            a = profits[(*key, row["variant"], str(seed))]
            b = profits[(*key, "LS", str(seed))]
            counts["wins" if a > b else "losses" if a < b else "ties"] += 1
        assert all(int(row[k]) == counts[k] for k in ("wins", "ties", "losses"))
    old = rows("../sa/raw-100x1.csv")
    for r in old:
        if r["method"] == "dp":
            continue
        name = {"base": "geo", "selected": "SA500"}.get(r["variant"], r["variant"])
        assert profits["100x1", "empty", name, r["seed"]] == int(r["profit_grosz"])
