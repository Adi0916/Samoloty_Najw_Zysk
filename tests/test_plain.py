"""Spójność projektu badania oraz załączonych wyników. Bez odtwarzania grafów."""

import math
from collections import defaultdict
from statistics import mean

import pytest

from research import ROOT
from research.plain_design import (
    DEFAULT,
    DETAILED,
    LOSS_PLN,
    PANELS,
    PROBABILITIES,
    PROFILES,
    SIZES,
    design,
    seeds,
)
from research.plain_summary import compare, summarize
from research.sa_analysis import read
from samoloty_najw_zysk.annealing import acceptance_probability
from samoloty_najw_zysk.weights import OPERATORS


def data(name):
    return read(ROOT / "research" / "plain" / (name + ".csv"))


@pytest.mark.parametrize("panel", PANELS)
def test_only_allowed_moves(panel):
    tasks, axes = design(panel)
    assert set(axes.values()) == set(tasks)
    for task in tasks.values():
        w = dict(zip(OPERATORS, task.config.weights, strict=True))
        assert w["window"] == w["retime"] == 0
        if task.mix == "four":
            assert task.config.weights == (1, 1, 1, 1, 0, 0, 0)
        if task.method == "LS10":
            assert task.config.steps % 10 == 0
        if task.method == "cold":
            assert acceptance_probability(-1, task.config.initial_pln) == 0
    if panel == "sweep":
        assert tasks[axes["control", "SA"]].config == DEFAULT


@pytest.mark.parametrize("percent", PROBABILITIES)
def test_p0_is_reparametrized_temperature(percent):
    tasks, axes = design("p0")
    cfg = tasks[axes["p0", str(percent)]].config
    assert acceptance_probability(-100 * LOSS_PLN, cfg.temperature(0)) == pytest.approx(
        percent / 100
    )
    assert cfg.temperature(cfg.steps - 1) == DEFAULT.final_pln


def test_disjoint_starts_and_paired_search_seeds():
    groups = []
    for panel in ("sweep", "validation", "holdout"):
        group = set()
        for i in PROFILES:
            plan, rs = seeds(panel, i)
            group.update([plan, *rs])
        assert len(group) == len(PROFILES) * (3 if panel == "validation" else 2)
        assert all(group.isdisjoint(other) for other in groups)
        groups.append(group)
    for i in PROFILES:
        assert seeds("sweep", i) == seeds("p0", i)
        assert seeds("confirm", i) == seeds("validation", i)


def test_paired_estimate_counts_profiles_once():
    rows = [
        {"plan_seed": i, "seed": j, "initial": 0, "dp": 10000, "best": b}
        for i, j, b in [(1, 1, 1000), (1, 2, 5000), (2, 3, 2000), (2, 4, 0)]
    ]
    control = [dict(x, best=1000) for x in reversed(rows)]
    result = compare(rows, control)
    assert (result["wins"], result["ties"], result["losses"]) == (1, 1, 0)
    assert result["adv_pp"] == 10
    with pytest.raises(ValueError, match="Brak pary"):
        compare(rows[:-1] + [rows[0]], control)
    control[0]["initial"] = 2
    with pytest.raises(ValueError):
        compare(rows, control)


def test_complete_experiment_and_published_means():
    plans = {}
    grouped = defaultdict(list)
    tasks = {panel: design(panel)[0] for panel in PANELS}
    total = 0
    for r in data("raw"):
        c, p, k = r["case"], r["panel"], r["run"]
        task = tasks[p][k]
        group = grouped[c, p, k]
        group.append(r)
        seed = (c, r["plan_seed"])
        start = (r["initial"], r["start_flights"])
        assert plans.setdefault(seed, start) == start
        assert int(r["start_flights"]) > 0
        best = int(r["best"])
        dp = int(r["dp"])
        assert int(r["initial"]) <= best <= dp
        assert math.isclose(float(r["gap"]), 100 * (1 - best / dp), abs_tol=1e-8)
        total += task.config.steps
        if task.method.startswith("LS"):
            continue
        assert (
            sum(
                int(r[f]) for f in ("invalid", "unchanged", "improved", "worse", "tied")
            )
            == task.config.steps
        )
        assert 0 <= int(r["accepted_worse"]) <= int(r["worse"])
        if task.method == "cold":
            assert int(r["accepted_worse"]) == 0
        assert int(r["final_grosz"]) <= best
    assert len(plans) == 540 and total == 18_967_500
    expected = {
        (c, p, k)
        for c in SIZES
        for p in PANELS
        if p == "validation" or c in DETAILED
        for k in tasks[p]
    }
    assert grouped.keys() == expected
    for summary in data("summary"):
        c, p, k = summary["case"], summary["panel"], summary["run"]
        g = grouped.pop((c, p, k))
        assert sorted((int(r["plan_seed"]), int(r["seed"])) for r in g) == sorted(
            (plan, z) for i in PROFILES for plan, rs in [seeds(p, i)] for z in rs
        )
        assert summary["method"] == tasks[p][k].method
        assert float(summary["gap"]) == pytest.approx(summarize(g)["gap"])
    assert not grouped


def test_reported_comparisons_and_curves():
    metrics = {(r["case"], r["panel"], r["run"]): r for r in data("summary")}
    for r in data("pairs"):
        c = r["case"]
        sa = metrics[c, r["panel"], r["run"]]
        other = metrics[c, r["ref_panel"], r["ref_run"]]
        assert (sa["mix"], sa["steps"]) == (other["mix"], other["steps"])
        assert sum(int(r[f]) for f in ("wins", "ties", "losses")) == len(PROFILES)
        assert float(r["adv_pp"]) == pytest.approx(
            float(other["gap"]) - float(sa["gap"]), abs=2e-9
        )
    ends = defaultdict(list)
    for c in DETAILED:
        for r in data("curves-" + c):
            if r["step"] == "1200":
                ends[c, r["run"]].append(int(r["best"]))
    assert len(ends) == 3 * len(DETAILED)
    for (c, k), values in ends.items():
        assert len(values) == len(PROFILES)
        assert mean(values) / 100 == pytest.approx(
            float(metrics[c, "sweep", k]["profit_pln"])
        )
