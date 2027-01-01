"""Spójność pomiarów, doboru parametrów i walidacji na trzech sieciach."""

from collections import defaultdict
from statistics import mean, stdev

import pytest

from research import ROOT
from research.sa_analysis import read
from research.synthesis_design import CASES, SEEDS, STARTS, experiment, plan_seed, seeds
from research.synthesis_summary import metadata, pairs, select

DATA = ROOT / "research" / "networks"
DP = {r["case"]: int(r["dp_grosz"]) for r in read(ROOT / "research/dense/info.csv")}


@pytest.mark.parametrize("case", CASES)
def test_complete_matched_design(case):
    folder = DATA / case
    inputs, lookup = {}, {}
    points = defaultdict(list)
    for stage, count in (("fit", 346), ("modes", 124), ("context", 12), ("check", 30)):
        groups = defaultdict(list)
        for r in read(folder / f"{stage}-raw.csv"):
            start, key, z = r["start"], r["key"], int(r["seed"])
            assert (r["case"], r["stage"], int(r["dp"])) == (case, stage, DP[case])
            assert r["profile"] == (str(plan_seed(z)) if start == "random" else "")
            assert start in (STARTS[:2] if stage in ("modes", "context") else STARTS)
            stamp = (r["initial"], r["start_flights"])
            assert inputs.setdefault((start, z), stamp) == stamp
            assert int(r["initial"]) <= int(r["best"]) <= DP[case]
            assert float(r["wall_ms"]) > 0 and float(r["cpu_ms"]) >= 0
            groups[start, key].append(r)
        assert len(groups) == count
        summaries = read(folder / f"{stage}-summary.csv")
        assert len(summaries) == count
        for row in summaries:
            start, key = row["start"], row["key"]
            group = groups.pop((start, key))
            assert sorted(int(r["seed"]) for r in group) == list(seeds(stage))
            assert int(row["n"]) == len(group) == 30
            if key.endswith("cold") or row["weights"] == "0 0 0 0 0 0 1":
                assert all(int(r["accepted"] or 0) == 0 for r in group)
            gaps = [100 * (1 - int(r["best"]) / DP[case]) for r in group]
            assert float(row["gap"]) == pytest.approx(mean(gaps), abs=1e-10)
            assert float(row["sd"]) == pytest.approx(stdev(gaps), abs=1e-10)
            for k in ("wall_ms", "cpu_ms"):
                assert float(row[k]) == pytest.approx(mean(float(r[k]) for r in group))
            lookup[stage, start, key] = float(row["gap"])
        for r in read(folder / f"{stage}-axes.csv"):
            gap = lookup[r["source_stage"], r["start"], r["key"]]
            if stage in ("fit", "modes"):
                points[r["start"], r["factor"]].append((gap, r["value"]))
    for r in read(DATA / "effects.csv"):
        if r["case"] != case:
            continue
        values = points.pop((r["start"], r["factor"]))
        assert len(values) == int(r["points"])
        assert min(values)[1] == r["best_setting"]
        assert max(values)[1] == r["worst_setting"]
        assert float(r["spread_pp"]) == pytest.approx(max(values)[0] - min(values)[0])
    assert all(len(v) == 1 for v in points.values())


@pytest.mark.parametrize("case", CASES)
def test_network_selection_and_paired_validation(case):
    folder = DATA / case
    rows = read(folder / "fit-summary.csv")
    choices = read(folder / "choices.csv")
    assert [r["start"] for r in choices] == list(STARTS)
    raw = read(folder / "check-raw.csv")
    stats = {(r["start"], r["key"]): r for r in read(folder / "check-summary.csv")}
    comparisons = []
    for choice in choices:
        s = choice["start"]
        computed = select([r for r in rows if r["start"] == s])
        assert choice == {"case": case, **{k: str(v) for k, v in computed.items()}}
        tasks, axis = experiment(s, choice["key"], choice["thermal"])
        for key, setting in tasks.items():
            for k, v in metadata(case, "check", s, key, setting).items():
                assert stats[s, key][k] == ("" if v is None else str(v))
        groups = defaultdict(list)
        for r in raw:
            if r["start"] == s:
                groups[r["key"]].append(r)
        comparisons.extend(pairs(groups, axis, case, s))
    assert read(folder / "pairs.csv") == [
        {k: str(v) for k, v in r.items()} for r in comparisons
    ]


def test_scale_and_reference_runs():
    expected = {f"{a}x{d}" for a in (100, 200, 500, 1000) for d in (1, 7, 30)}
    assert {p.stem[6:] for p in DATA.glob("scale-*.csv")} == expected - set(CASES)
    reference = {
        (r["case"], r["label"], r["seed"]): r
        for r in read(ROOT / "research/sa_grid/raw.csv")
    }
    for case in expected:
        if case in CASES:
            rows = [
                r
                for r in read(DATA / case / "fit-raw.csv")
                if r["key"] == "ref.base" and r["start"] in STARTS[:2]
            ]
        else:
            rows = read(DATA / f"scale-{case}.csv")
        assert len(rows) == 60
        assert {(r["start"], int(r["seed"])) for r in rows} == {
            (s, z) for s in STARTS[:2] for z in SEEDS
        }
        for r in rows:
            assert r["case"] == case and int(r["dp"]) == DP[case]
            assert int(r["initial"]) <= int(r["best"]) <= DP[case]
            if case in CASES:
                label = "start.random" if r["start"] == "random" else "blend.half"
                assert r["best"] == reference[case, label, r["seed"]]["best_grosz"]


@pytest.mark.parametrize("stage", ["fit", "modes"])
def test_reference_network_reproduces_profits(stage):
    def index(path):
        return {
            (r["start"], r["key"], r["seed"]): r["best"]
            for r in read(path / f"{stage}-raw.csv")
        }

    assert index(DATA / "200x7") == index(ROOT / "research/synthesis")
