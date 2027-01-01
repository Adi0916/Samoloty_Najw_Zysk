"""SA na modelu i operatorach z mastera, bez połączeń z siecią."""

import csv
import math
import random
import sys
from dataclasses import replace
from unittest.mock import patch

import pytest
from helpers import make_problem
from oracle import brute_force_optimum, random_airports, random_states

from samoloty_najw_zysk import cli
from samoloty_najw_zysk.annealing import (
    COOLING,
    STARTS,
    SAConfig,
    acceptance_probability,
    anneal,
    initial_schedule,
)
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.exact import solve_exact
from samoloty_najw_zysk.models import Flight, FlightSchedule
from samoloty_najw_zysk.validation import validate_schedule

MODULE = "samoloty_najw_zysk.annealing"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"steps": 0},
        {"steps": 2.5},
        {"per_level": 0},
        {"per_level": -1},
        {"initial_pln": 0},
        {"initial_pln": float("inf")},
        {"final_pln": float("nan")},
        {"final_pln": -5},
        {"final_pln": 10001},
        {"cooling": "bad"},
        {"alpha": 0},
        {"alpha": 1.1},
        {"alpha": float("nan")},
        {"cooling": "linear", "alpha": 0.95},
    ],
)
def test_bad_parameters(kwargs):
    with pytest.raises(ValueError):
        SAConfig(**kwargs)


@pytest.mark.parametrize(
    ("curve", "middle"),
    [("geometric", 1000), ("linear", 5050), ("reciprocal", 20000 / 101)],
)
def test_endpoints_and_level_midpoint(curve, middle):
    cfg = SAConfig(steps=21, per_level=10, cooling=curve)
    assert [cfg.temperature(i) for i in range(10)] == [10000] * 10
    assert cfg.temperature(10) == pytest.approx(middle)
    assert cfg.temperature(19) == pytest.approx(middle)
    assert cfg.temperature(20) == 100
    with pytest.raises(IndexError):
        cfg.temperature(21)


def test_fixed_alpha_floor_and_single_level():
    cfg = SAConfig(steps=5, per_level=1, alpha=0.1)
    assert [cfg.temperature(i) for i in range(5)] == pytest.approx(
        [10000, 1000, 100, 100, 100]
    )
    assert replace(cfg, alpha=1).temperature(4) == 10000
    assert SAConfig(steps=1).temperature(0) == 10000


def test_currency_and_metropolis():
    assert acceptance_probability(-100000, 1000) == pytest.approx(math.exp(-1))
    assert acceptance_probability(-100000, 2000) > acceptance_probability(-100000, 1000)
    assert acceptance_probability(-200000, 1000) < acceptance_probability(-100000, 1000)
    assert acceptance_probability(0, 1000) == acceptance_probability(1, 1000) == 1
    assert acceptance_probability(-(10**9), 0.01) == 0
    with pytest.raises(ValueError):
        acceptance_probability(-1, 0)


@pytest.mark.parametrize(
    ("temp", "expected"), [(0.001, "reject"), (1e12, "accept_worse")]
)
def test_accept_or_reject_and_retain_best(tmp_path, temp, expected):
    p = make_problem(tmp_path, horizon=96)
    best = solve_exact(p)
    assert best.operating_profit_grosz > 0
    cfg = SAConfig(steps=1, initial_pln=temp, final_pln=temp)
    with patch(MODULE + ".sample_neighbor", return_value=FlightSchedule()):
        result = anneal(p, best.schedule, cfg, 42, record=True)
    entry = result.trace[-1]
    assert entry.decision == expected and entry.draw == random.Random(42).random()
    assert result.worse == 1 and result.accepted_worse == int(
        expected == "accept_worse"
    )
    assert result.schedule == best.schedule
    assert result.final_grosz == (
        0 if expected == "accept_worse" else result.operating_profit_grosz
    )


def test_neutral_change_and_non_moves(tmp_path):
    p = make_problem(tmp_path, horizon=96)
    a = FlightSchedule((Flight("EPWA", "EPKK", 24), Flight("EPKK", "EPWA", 48)))
    b = FlightSchedule((replace(a.flights[0], departure_slot=25), a.flights[1]))
    assert schedule_profit_grosz(p, a) == schedule_profit_grosz(p, b) > 0
    with patch(MODULE + ".sample_neighbor", side_effect=[None, a, b, b]):
        result = anneal(p, a, SAConfig(steps=4), 0, record=True)
    assert [r.decision for r in result.trace] == [
        "start",
        "invalid",
        "unchanged",
        "tie",
        "unchanged",
    ]
    assert result.invalid == 1 and result.tied == 1 and result.unchanged == 2
    assert result.schedule == a and result.best_step == 0


@pytest.mark.parametrize("start", STARTS)
@pytest.mark.parametrize("curve", COOLING)
def test_replay_budget_and_bound(tmp_path, start, curve):
    p = make_problem(tmp_path, horizon=192)
    initial = initial_schedule(p, start)
    config = SAConfig(steps=121, per_level=7, cooling=curve)
    result = anneal(p, initial, config, 7, record=True)
    assert result == anneal(p, initial, config, 7, record=True)
    assert replace(result, trace=()) == anneal(p, initial, config, 7)
    assert len(result.trace) == 122
    assert (
        result.invalid + result.unchanged + result.improved + result.tied + result.worse
        == 121
    )
    assert 0 <= result.accepted_worse <= result.worse
    assert validate_schedule(result.schedule, p) == []
    assert (
        schedule_profit_grosz(p, initial)
        <= result.operating_profit_grosz
        <= solve_exact(p).operating_profit_grosz
    )
    assert schedule_profit_grosz(p, result.schedule) == result.operating_profit_grosz
    history = [step.best_grosz for step in result.trace]
    assert history == sorted(history)
    assert history.index(max(history)) == result.best_step
    assert result.trace[-1].current_grosz == result.final_grosz


@pytest.mark.parametrize("seed", range(8))
def test_independent_enumeration_bound(tmp_path, seed):
    rows = random_airports(3, seed)
    p = make_problem(
        tmp_path,
        rows=rows,
        horizon=28,
        turnaround_slots=3,
        states=random_states(rows, seed),
    )
    bound, _ = brute_force_optimum(p)
    result = anneal(p, FlightSchedule(), SAConfig(steps=150), seed)
    assert 0 <= result.operating_profit_grosz <= bound
    assert validate_schedule(result.schedule, p) == []


def test_no_edges_and_invalid_start(tmp_path):
    p = make_problem(tmp_path, maximum_range_km=1)
    result = anneal(p, FlightSchedule(), SAConfig(steps=20), 42)
    assert result.operating_profit_grosz == 0 and result.invalid == 20
    with pytest.raises(ValueError):
        anneal(p, FlightSchedule((Flight("EPWA", "EPKK", 0),)))
    with pytest.raises(ValueError):
        initial_schedule(p, "typo")


def test_negative_start_has_empty_alternative(tmp_path):
    p = make_problem(tmp_path, horizon=96, fuel_price_grosz_per_liter=10**7)
    bad = FlightSchedule((Flight("EPWA", "EPKK", 24), Flight("EPKK", "EPWA", 48)))
    assert schedule_profit_grosz(p, bad) < 0
    result = anneal(p, bad, SAConfig(steps=12), 12)
    assert result.schedule == FlightSchedule() and result.operating_profit_grosz == 0


@pytest.mark.parametrize(
    ("method", "methods"),
    [
        ("sa", ["sa"]),
        ("all", ["dp", "heuristic"]),
        ("all-sa", ["dp", "heuristic", "sa"]),
    ],
)
def test_cli_methods_keep_master_csv(tmp_path, method, methods):
    p = make_problem(tmp_path, horizon=96)
    target = tmp_path / "plan.csv"
    args = [
        "cli",
        "--method",
        method,
        "--seed",
        "9",
        "--iterations",
        "2",
        "--samples",
        "3",
        "--sa-steps",
        "80",
        "--sa-cooling",
        "linear",
        "--sa-start",
        "empty",
    ]
    original = cli.write_results_csv
    with (
        patch.object(sys, "argv", args),
        patch.object(cli, "build_problem", return_value=p),
        patch.object(
            cli,
            "write_results_csv",
            side_effect=lambda results, problem: original(results, problem, target),
        ),
    ):
        cli.main()
    with target.open(encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        assert (
            tuple(reader.fieldnames) == cli.CSV_FIELDS and len(reader.fieldnames) == 17
        )
        summaries = [row for row in reader if row["record_type"] == "summary"]
    assert [r["method"] for r in summaries] == methods
    if "sa" in methods:
        expected = anneal(p, FlightSchedule(), SAConfig(steps=80, cooling="linear"), 9)
        assert summaries[-1]["heuristic_start"] == "empty"
        assert (
            summaries[-1]["operating_profit_pln"]
            == f"{expected.operating_profit_grosz / 100:.2f}"
        )


def test_invalid_cli_rejected_before_network():
    with (
        patch.object(sys, "argv", ["cli", "--method", "sa", "--sa-t0", "-1"]),
        patch.object(cli, "build_problem") as build,
    ):
        with pytest.raises(SystemExit) as exc:
            cli.main()
    assert exc.value.code == 2
    build.assert_not_called()
