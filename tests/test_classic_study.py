"""Kontrola pełności serii bez window i retime oraz zgodności z wynikami W50."""

from collections import defaultdict
from statistics import mean

import pytest

from research import ROOT
from research.classic_design import grid, select_runs, validation
from research.sa_analysis import read
from research.synthesis_design import CASES, STARTS, plan_seed, seeds


@pytest.mark.parametrize("case", CASES)
def test_short_budgets(case):
    folder = ROOT / "research/classic" / case
    raw = read(folder / "short-raw.csv")
    pairs = read(folder / "short-pairs.csv")
    assert len(raw) == 540 and len(pairs) == 12
    check = {
        (r["start"], r["seed"]): (r["initial"], r["dp"], r["profile"])
        for r in read(folder / "raw.csv")
        if r["stage"] == "check"
    }
    data = {}
    for r in raw:
        assert check[r["start"], r["seed"]] == (r["initial"], r["dp"], r["profile"])
        if r["key"].endswith(".cold"):
            assert int(r["accepted_worse"]) == 0
        data[r["start"], int(r["seed"]), r["key"]] = int(r["best"])
    for row in pairs:
        s, n, vs = row["start"], row["n"], row["vs"]
        differences = [
            data[s, z, n + ".SA"] - data[s, z, n + "." + vs] for z in seeds("check")
        ]
        assert int(row["wins"]) == sum(x > 0 for x in differences)
        assert float(row["adv_pp"]) == pytest.approx(
            100 * mean(differences) / int(raw[0]["dp"])
        )


@pytest.mark.parametrize("case", CASES)
def test_classic_results(case):
    folder = ROOT / "research/classic" / case
    summaries = {
        (r["stage"], r["start"], r["key"]): r for r in read(folder / "summary.csv")
    }
    grouped = defaultdict(list)
    inputs = {}
    raw = read(folder / "raw.csv")
    reference = {
        (r["start"], r["seed"]): r
        for r in read(ROOT / "research/networks" / case / "fit-raw.csv")
        if r["key"] == "mix.four"
    }
    for r in raw:
        stage, start, key = r["stage"], r["start"], r["key"]
        assert r["case"] == case
        z = int(r["seed"])
        assert r["profile"] == (str(plan_seed(z)) if start == "random" else "")
        stamp = (r["initial"], r["dp"], r["start_flights"])
        assert inputs.setdefault((start, z), stamp) == stamp
        assert int(r["initial"]) <= int(r["best"]) <= int(r["dp"])
        grouped[stage, start, key].append(r)
    assert grouped.keys() == summaries.keys()
    for k, g in grouped.items():
        row = summaries[k]
        assert int(row["n"]) == 30
        assert sorted(int(r["seed"]) for r in g) == list(seeds(k[0]))
        assert float(row["gap"]) == pytest.approx(
            mean(100 * (1 - int(r["best"]) / int(r["dp"])) for r in g), abs=1e-10
        )
        w = list(map(int, row["weights"].split()))
        assert w[4] == w[6] == 0
        if row["stage"] == "check":
            assert not w[5] and row["steps"] == "1200"
        if row["method"] == "cold":
            assert all(int(r["accepted_worse"]) == 0 for r in g)
    tasks, axes = grid()
    assert len(tasks) == 100
    choices = read(folder / "choices.csv")
    assert [r["start"] for r in choices] == list(STARTS)
    for r in choices:
        s = r["start"]
        choice = select_runs([item for k in tasks for item in grouped["fit", s, k]])
        assert choice == (r["thermal"], r["full"])
        for item in grouped["fit", s, axes["control", "SA"]]:
            ref = reference[s, item["seed"]]
            assert all(
                ref[k] == item[k]
                for k in ("initial", "dp", "start_flights", "best", "best_step")
            )
        jobs, checks = validation(*choice)
        for k, obj in jobs.items():
            summary = summaries["check", s, k]
            assert summary["mix"] == obj.mix and summary["method"] == obj.method
        comparisons = [p for p in read(folder / "pairs.csv") if p["start"] == s]
        assert len(comparisons) == 11
        for cmp in comparisons:
            a, b = cmp["run"], cmp["vs"]
            left = checks["check", a]
            right = checks["check", "base" if b == "base" else a + "." + b]

            def values(k, start=s):
                return {r["seed"]: int(r["best"]) for r in grouped["check", start, k]}

            u, v = values(left), values(right)
            diffs = [u[z] - v[z] for z in u]
            dp = int(grouped["check", s, left][0]["dp"])
            assert int(cmp["wins"]) == sum(d > 0 for d in diffs)
            assert int(cmp["ties"]) == diffs.count(0)
            assert int(cmp["losses"]) == sum(d < 0 for d in diffs)
            assert float(cmp["adv_pp"]) == pytest.approx(100 * mean(diffs) / dp)
