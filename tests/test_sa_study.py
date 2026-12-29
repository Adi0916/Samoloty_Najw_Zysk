"""Kontrola dołączonych wyników z pominięciem zależności od czasu CPU."""

import csv
import json
import math
import statistics
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "research" / "sa"


def read(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


@pytest.mark.parametrize("key", ["3x1", "5x7", "10x30", "100x1"])
def test_study_consistency(key):
    meta = json.loads((DATA / "study.json").read_text(encoding="utf-8"))
    raw = read(f"raw-{key}.csv") + [r for r in read("control.csv") if r["case"] == key]
    table = read(f"summary-{key}.csv") + [
        r for r in read("control-summary.csv") if r["case"] == key
    ]
    dp = int(raw[0]["profit_grosz"])
    assert dp > 0 and raw[0]["method"] == "dp"
    plans = read(f"plans-{key}.csv")
    assert {r["variant"] for r in raw} == {r["variant"] for r in table}
    for r in raw:
        score = int(r["profit_grosz"])
        assert 0 <= score <= dp == int(r["dp_grosz"])
        assert float(r["gap_pct"]) == pytest.approx(100 * (dp - score) / dp, abs=1e-8)
        if r["method"] == "sa":
            assert sum(
                int(r[k]) for k in ("invalid", "unchanged", "improved", "tied", "worse")
            ) == int(r["attempts"])
            assert 0 <= int(r["accepted_worse"]) <= int(r["worse"])
            if r["variant"] == "control":
                assert int(r["accepted_worse"]) == 0
    for line in table:
        group = [r for r in raw if r["variant"] == line["variant"]]
        n = 1 if line["variant"] == "DP" else meta["repeats"]
        assert len(group) == len(set(r["seed"] for r in group)) == int(line["n"]) == n
        assert float(line["median_gap"]) == pytest.approx(
            statistics.median(float(r["gap_pct"]) for r in group), abs=1e-6
        )
        assert int(line["optima"]) == sum(int(r["profit_grosz"]) == dp for r in group)
        if line["variant"] == "control":
            continue
        legs = [f for f in plans if f["variant"] == line["variant"]]
        assert len(legs) == int(group[0]["flights"])
        assert sum(int(f["profit_grosz"]) for f in legs) == int(
            group[0]["profit_grosz"]
        )
        assert legs[0]["origin"] == legs[-1]["destination"] == "EPWA"
        for a, b in zip(legs, legs[1:]):
            assert (
                a["destination"] == b["origin"]
                and int(b["departure"]) >= int(a["arrival"]) + 8
            )
        for f in legs:
            assert int(f["arrival"]) <= 96 * int(key.split("x")[1])
            assert int(f["profit_grosz"]) == min(180, int(f["demand"])) * int(
                f["price_grosz"]
            ) - int(f["cost_grosz"])


@pytest.mark.parametrize("path", sorted(DATA.glob("trace-*.csv")), ids=lambda p: p.stem)
def test_trace_decisions(path):
    _, key, variant = path.stem.split("-", 2)
    raw = next(r for r in read(f"raw-{key}.csv") if r["variant"] == variant)
    trace = read(path.name)
    assert len(trace) == int(raw["attempts"]) + 1
    current = int(trace[0]["current_grosz"])
    high = max(0, current)
    for i, r in enumerate(trace[1:], 1):
        assert int(r["step"]) == i
        if r["candidate_grosz"]:
            x = int(r["candidate_grosz"])
            delta = x - current
            assert int(r["delta_grosz"]) == delta
            prob = math.exp(min(0, delta / 100 / float(r["temperature_pln"])))
            assert float(r["probability"]) == pytest.approx(prob)
            if delta >= 0 or float(r["draw"]) < prob:
                current = x
                assert r["decision"] == (
                    "improve" if delta > 0 else "tie" if delta == 0 else "accept_worse"
                )
            else:
                assert r["decision"] == "reject"
        else:
            assert r["decision"] in {"invalid", "unchanged"}
        high = max(high, current)
        assert current == int(r["current_grosz"]) and high == int(r["best_grosz"])
    assert high == int(raw["profit_grosz"]) and current == int(raw["final_grosz"])
