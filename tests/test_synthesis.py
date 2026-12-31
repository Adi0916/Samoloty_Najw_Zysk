"""Kontrola syntezy bez ponownego budowania pełnego grafu."""

from collections import defaultdict
from statistics import mean

import pytest

from research import ROOT
from research.sa_analysis import read
from research.sa_grid import MAIN
from research.synthesis_design import (
    CASES,
    SEEDS,
    SHARES,
    STARTS,
    TEST,
    experiment,
    modes,
    plan,
    plan_seed,
)
from research.synthesis_summary import select
from samoloty_najw_zysk.annealing import SAConfig
from samoloty_najw_zysk.neighborhoods import MODES
from samoloty_najw_zysk.weights import OPERATORS


def csv_rows(name):
    return read(ROOT / "research" / "synthesis" / (name + ".csv"))


@pytest.mark.parametrize("start", STARTS)
def test_settings_by_start(start):
    tasks, axes = plan(start)
    assert set(axes.values()) == set(tasks)
    assert len(set(tasks.values())) == len(tasks)
    for pct in SHARES:
        cfg = tasks[axes["share", str(pct)]].cfg
        assert cfg.weights[-1] * 100 == sum(cfg.weights) * pct
    for i, op in enumerate(OPERATORS):
        cfg = tasks[axes["single", op]].cfg
        assert cfg.weights[i] == 1 == sum(cfg.weights)
    assert axes["share", "50"] == axes["ref", "base"]
    assert axes["single", "window"] == axes["share", "100"]
    for mode in MODES:
        trial = tasks[axes["mode", mode]]
        assert trial.mode == mode and trial.cfg.weights is None


def test_separate_series_and_choice_without_test_data():
    assert not set(TEST) & set(SEEDS)
    assert {plan_seed(z) for z in TEST}.isdisjoint(plan_seed(z) for z in SEEDS)
    rows = csv_rows("fit-summary")
    for choice in csv_rows("choices"):
        start = choice["start"]
        matching = [r for r in rows if r["start"] == start]
        computed = select(matching)
        assert choice == {k: str(v) for k, v in computed.items()}
        tasks, axes = experiment(start, choice["key"], choice["thermal"])
        assert all(obj.cfg.steps == 1200 for obj in tasks.values())
        assert tasks[axes["check", "thermal"]].cfg.weights == MAIN
        assert (
            len(
                {tasks[axes["check", k]].cfg.weights for k in ("LS10", "cold", "tuned")}
            )
            == 1
        )


@pytest.mark.parametrize(
    "stage,n,groups", [("fit", 10380, 346), ("modes", 3720, 124), ("check", 2700, 90)]
)
def test_raw_data_settings_and_means(stage, n, groups):
    data = csv_rows(stage + "-raw")
    assert len(data) == n
    summary = {
        (r["case"], r["start"], r["key"]): r for r in csv_rows(stage + "-summary")
    }
    grouped = defaultdict(list)
    inputs = {}
    archive = {
        (r["label"], r["seed"]): r
        for r in read(ROOT / "research/sa_grid/raw.csv")
        if r["case"] == "200x7"
    }
    for r in data:
        assert r["stage"] == stage
        key = (r["case"], r["start"], r["key"])
        grouped[key].append(r)
        seed = int(r["seed"])
        assert r["profile"] == (str(plan_seed(seed)) if r["start"] == "random" else "")
        stamp = (r["initial"], r["start_flights"], r["dp"])
        assert inputs.setdefault((*key[:2], seed), stamp) == stamp
        assert int(r["initial"]) <= int(r["best"]) <= int(r["dp"])
        if r["source"] != "new":
            old = archive[r["source"].split("/")[1], r["seed"]]
            assert stage == "fit" and r["best"] == old["best_grosz"]
            assert stamp == (
                old["initial_grosz"],
                old["start_flights"],
                old["dp_grosz"],
            )
        if summary[key]["weights"] == "0 0 0 0 0 0 1" and r["accepted"]:
            assert int(r["accepted"]) == 0
    assert len(summary) == groups and grouped.keys() == summary.keys()
    for key, rows in grouped.items():
        assert sorted(int(r["seed"]) for r in rows) == list(
            TEST if stage == "check" else SEEDS
        )
        gap = mean(100 * (1 - int(r["best"]) / int(r["dp"])) for r in rows)
        assert gap == pytest.approx(float(summary[key]["gap"]), abs=1e-10)


def test_modes_reuse_exact_reference():
    tasks, axes = modes()
    references = {r["key"] for r in csv_rows("fit-summary")}
    for r in csv_rows("modes-axes"):
        trial = tasks[axes[r["factor"], r["value"]]]
        if trial.cfg == SAConfig():
            assert r["source_stage"] == "fit"
            assert r["key"] == "mode." + trial.mode and r["key"] in references
        else:
            assert r["source_stage"] == "modes"
            assert tasks[r["key"]] == trial


@pytest.mark.parametrize(
    "full,thermal",
    [
        ("single.window", "steps.300"),
        ("control.cold", "ref.base"),
        ("ref.base", "single.shift"),
    ],
)
def test_invalid_holdout_settings_are_rejected(full, thermal):
    with pytest.raises(ValueError):
        experiment("random", full, thermal)


def test_record_series_and_launch_control():
    raw = {(r["start"], r["key"], r["seed"]): r for r in csv_rows("fit-raw")}
    for s in ("profit_time", "random", "empty"):
        series = defaultdict(list)
        for r in csv_rows("progress-" + s):
            series[s, r["key"], r["seed"]].append(r)
        assert len(series) == len(SEEDS) * (4 if s == "empty" else 3)
        for key, rows in series.items():
            assert [int(r["step"]) for r in rows] == list(range(0, 1201, 30))
            best = [int(r["best"]) for r in rows]
            assert best == sorted(best)
            assert rows[-1]["best"] == raw[key]["best"]
    for r in csv_rows("launch"):
        assert bool(r["first_positive"]) == (int(r["best"]) > 0)
        assert r["best"] == raw["empty", r["key"], r["seed"]]["best"]


def test_check_compares_matched_pairs():
    data = {
        (r["case"], r["start"], r["key"], int(r["seed"])): r
        for r in csv_rows("check-raw")
    }
    pairs = csv_rows("pairs")
    assert len(pairs) == len(CASES) * len(STARTS) * 6
    for pair in pairs:
        c, s = pair["case"], pair["start"]
        differences = []
        for z in TEST:
            left = data[c, s, pair["run"], z]
            right = data[c, s, pair["vs"], z]
            differences.append(
                100 * (int(left["best"]) - int(right["best"])) / int(left["dp"])
            )
        assert float(pair["adv_pp"]) == pytest.approx(mean(differences))
        assert int(pair["wins"]) == sum(d > 0 for d in differences)
        assert int(pair["ties"]) == differences.count(0)
        if pair["vs"] == "cold" and s in ("profit_time", "profit_cost", "random"):
            assert differences == [0] * len(TEST)
