"""Niezależna kontrola załączonych danych, bez uruchamiania NumPy."""

import csv
from collections import defaultdict
from pathlib import Path
from statistics import median

import pytest

FOLDER = Path(__file__).resolve().parents[1] / "research" / "moves"


def read(name):
    with (FOLDER / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


@pytest.mark.parametrize(("name", "expected"), [("raw", 1800), ("scaled", 600), ("random", 1800)])
def test_run_and_summary(name, expected):
    rows = read(name)
    assert len(rows) == expected
    groups = defaultdict(list)
    for r in rows:
        groups[r["case"], r["method"], r["mode"]].append(r)
        z = int(r["profit_grosz"])
        dp = int(r["dp_grosz"])
        assert int(r["initial_grosz"]) <= z <= dp
        assert float(r["gap_pct"]) == pytest.approx(100 * (dp - z) / dp, abs=1e-8)
        assert int(r["attempts"]) % 10 == 0
    table = read(name + "-summary")
    assert len(table) == len(groups) == expected // 30
    for r in table:
        case, method, mode = r["case"], r["method"], r["mode"]
        group = groups[case, method, mode]
        assert sorted(int(g["seed"]) for g in group) == list(range(30, 60))
        assert median(int(g["profit_grosz"]) for g in group) / 100 == pytest.approx(
            float(r["median_pln"]), abs=1e-6
        )
        assert median(float(g["gap_pct"]) for g in group) == pytest.approx(
            float(r["median_gap"]), abs=1e-6
        )
        base = {
            g["seed"]: int(g["profit_grosz"]) for g in groups[case, method, "classic"]
        }
        assert int(r["wins"]) == sum(
            int(g["profit_grosz"]) > base[g["seed"]] for g in group
        )


def test_trace_best_of_ten():
    rows = read("ls-200x7")
    assert len(rows) == 3600
    for start in range(0, len(rows), 10):
        group = rows[start : start + 10]
        initial = int(group[0]["before_grosz"])
        assert {int(r["before_grosz"]) for r in group} == {initial}
        values = [
            int(r["candidate_grosz"]) if r["candidate_grosz"] else initial
            for r in group
        ]
        best = max(initial, *values)
        winners = [i for i, r in enumerate(group) if r["selected"] == "1"]
        assert winners == ([values.index(best)] if best > initial else [])
        if group[0]["iteration"] != "120":
            assert best == int(rows[start + 10]["before_grosz"])


def test_repeated_settings():
    index = {
        (r["case"], r["method"], r["seed"]): int(r["profit_grosz"])
        for r in read("raw")
        if r["mode"] == "window"
    }
    t = read("temperature")
    assert len(t) == 240
    for r in t:
        if float(r["t0"]) == 500:
            assert index[r["case"], "SA500", r["seed"]] == int(r["profit_grosz"])
        if float(r["t0"]) < 1:
            assert int(r["accepted_worse"]) == 0
    for case in ("200x7", "1000x30"):
        data = read("budget-" + case)
        assert len(data) == 240
        for r in data:
            if r["attempts"] == "1200":
                assert index[case, r["method"], r["seed"]] == int(r["profit_grosz"])
        for seed in range(30, 60):
            curve = sorted(
                (int(r["attempts"]), int(r["profit_grosz"]))
                for r in data
                if int(r["seed"]) == seed and r["method"] == "LS"
            )
            assert [v for _, v in curve] == sorted(v for _, v in curve)


def test_curves_and_plans():
    expected = {
        (r["case"], r["method"], r["mode"]): int(r["profit_grosz"])
        for r in read("raw")
        if r["seed"] == "30"
    }
    groups = defaultdict(list)
    sums = defaultdict(int)
    for r in read("curves"):
        groups[r["case"], r["method"], r["mode"]].append(int(r["best_grosz"]))
    for r in read("plans"):
        sums[r["case"], r["method"], r["mode"]] += int(r["profit_grosz"])
    assert dict(sums) == expected
    assert len(groups) == len(expected) == 60
    for key, curve in groups.items():
        assert (
            len(curve) == 121 and curve == sorted(curve) and curve[-1] == expected[key]
        )
