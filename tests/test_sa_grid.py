"""Spójność kompletu doświadczeń SA, także po rozpakowaniu bez NumPy."""

from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path
from statistics import median

import pytest

from research.sa_analysis import read
from research.sa_grid import CASES, FULL, SEEDS, design
from samoloty_najw_zysk.weights import OPERATORS

ROOT = Path(__file__).resolve().parents[1] / "research" / "sa_grid"


def test_full_grid_and_medians():
    rows = read(ROOT / "raw.csv")
    summaries = read(ROOT / "summary.csv")
    expected = {(c, t.label): t for c in CASES for t in design(c)[0]}
    groups = defaultdict(list)
    assert len(rows) == len(expected) * len(SEEDS) == 11100
    assert len(summaries) == len(expected) == 370
    assert {(r["case"], r["label"]) for r in summaries} == expected.keys()
    dp = {r["case"]: r["dp_grosz"] for r in read(ROOT.parent / "dense" / "info.csv")}
    for r in rows:
        key = r["case"], r["label"]
        groups[key].append(r)
        cfg = expected[key].config
        score = int(r["best_grosz"])
        assert (
            max(0, int(r["initial_grosz"]), int(r["final_grosz"]))
            <= score
            <= int(r["dp_grosz"])
        )
        assert r["dp_grosz"] == dp[r["case"]]
        assert float(r["gap"]) == pytest.approx(
            100 * (1 - score / int(r["dp_grosz"])), abs=1e-8
        )
        assert sum(int(r[m]) for m in OPERATORS) == cfg.steps
        assert all(w or int(r[m]) == 0 for m, w in zip(OPERATORS, cfg.weights))
        assert (
            sum(
                int(r[x]) for x in ("invalid", "unchanged", "improved", "worse", "tied")
            )
            == cfg.steps
        )
        assert 0 <= int(r["accepted"]) <= int(r["worse"])
        if cfg.initial_pln < 1:
            assert int(r["accepted"]) == 0
        if not any(cfg.weights[:4]) and not cfg.weights[5]:
            assert int(r["worse"]) == 0
    for s in summaries:
        key = s["case"], s["label"]
        group = groups[key]
        assert sorted(int(r["seed"]) for r in group) == list(SEEDS)
        assert float(s["gap"]) == median(float(r["gap"]) for r in group)
        assert float(s["profit"]) == median(int(r["best_grosz"]) for r in group) / 100
        assert tuple(map(float, s["weights"].split())) == expected[key].config.weights
        assert sum(int(s[k]) for k in ("wins", "ties", "losses")) == len(SEEDS)
    mapping = read(ROOT / "groups.csv")
    assert Counter(
        (r["case"], r["group"], r["value"], r["label"]) for r in mapping
    ) == Counter((c, g, v, l) for c in CASES for g, v, l in design(c)[1])


@pytest.mark.parametrize("case", FULL)
def test_record_attribution(case):
    raw = {
        int(r["seed"]): r
        for r in read(ROOT / "raw.csv")
        if r["case"] == case and r["label"] == "blend.half"
    }
    decisions = read(ROOT / "decisions.csv")
    progress = read(ROOT / "progress.csv")
    for seed in SEEDS:
        stats = [r for r in decisions if r["case"] == case and int(r["seed"]) == seed]
        points = [r for r in progress if r["case"] == case and int(r["seed"]) == seed]
        assert [x["operator"] for x in stats] == list(OPERATORS)
        assert [int(r["step"]) for r in points] == list(range(0, 1201, 30))
        assert points[-1]["best_grosz"] == raw[seed]["best_grosz"]
        assert sum(int(x["gain_grosz"]) for x in stats) == int(
            raw[seed]["best_grosz"]
        ) - int(raw[seed]["initial_grosz"])
        for x in stats:
            assert int(x["draws"]) == int(raw[seed][x["operator"]])
            assert int(x["draws"]) == sum(
                int(x[k])
                for k in (
                    "invalid",
                    "unchanged",
                    "improve",
                    "tie",
                    "accept_worse",
                    "reject",
                )
            )
    for name, label in (("main", "blend.half"), ("hot", "initial.200000")):
        trace = read(ROOT / f"trace-{case}-{name}.csv")
        assert len(trace) == 1201
        ref = next(
            r
            for r in read(ROOT / "raw.csv")
            if r["case"] == case
            and r["label"] == label
            and int(r["seed"]) == SEEDS.start
        )
        assert trace[-1]["best_grosz"] == ref["best_grosz"]


@pytest.mark.parametrize("move", OPERATORS)
def test_diagram(move):
    rows = [r for r in read(ROOT / "examples.csv") if r["operator"] == move]
    a, b = ([r for r in rows if r["phase"] == key] for key in ("before", "after"))
    assert (
        a[0]["origin"] == b[0]["origin"]
        and a[-1]["destination"] == b[-1]["destination"]
    )
    for seq in (a, b):
        for x, y in pairwise(seq):
            assert x["destination"] == y["origin"]
            assert int(y["departure"]) >= int(x["arrival"]) + 8
    assert sum(int(y["profit_grosz"]) for y in b) - sum(
        int(x["profit_grosz"]) for x in a
    ) == int(a[0]["delta_grosz"])


def test_context_runs():
    data = read(ROOT / "context.csv")
    summary = read(ROOT / "context-summary.csv")
    assert len(data) == 1920
    assert len(summary) == 32
    reference = {(r["case"], r["label"], r["seed"]): r for r in read(ROOT / "raw.csv")}
    groups = defaultdict(dict)
    for r in data:
        key = r["case"], r["label"], r["seed"]
        g = groups[r["case"], r["label"], r["method"]]
        assert r["seed"] not in g
        g[r["seed"]] = r
        assert r["initial_grosz"] == reference[key]["initial_grosz"]
        assert r["dp_grosz"] == reference[key]["dp_grosz"]
        assert int(r["initial_grosz"]) <= int(r["best_grosz"]) <= int(r["dp_grosz"])
        if r["method"] == "SA":
            assert r["best_grosz"] == reference[key]["best_grosz"]
        assert float(r["wall_ms"]) > 0 and float(r["cpu_ms"]) >= 0
    for r in summary:
        for m in ("SA", "LS"):
            g = groups[r["case"], r["label"], m]
            assert set(g) == set(map(str, SEEDS))
            for f in ("gap", "wall_ms", "cpu_ms"):
                assert median(float(v[f]) for v in g.values()) == float(r[m + "_" + f])
        a, b = [groups[r["case"], r["label"], m] for m in ("SA", "LS")]
        assert int(r["sa_wins"]) == sum(
            int(a[i]["best_grosz"]) > int(b[i]["best_grosz"]) for i in a
        )
