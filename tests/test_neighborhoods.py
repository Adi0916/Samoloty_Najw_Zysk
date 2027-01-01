"""Weryfikacja ruchów niezależną enumeracją i badanie mechanizmu LS."""

import random
import sys
from unittest.mock import patch

import pytest
from helpers import make_problem

from samoloty_najw_zysk import cli, search
from samoloty_najw_zysk.annealing import SAConfig, anneal
from samoloty_najw_zysk.calculations import schedule_profit_grosz as score
from samoloty_najw_zysk.exact import solve_exact
from samoloty_najw_zysk.models import Flight, FlightSchedule
from samoloty_najw_zysk.neighborhoods import (
    MODES,
    bounds,
    rebuild_window,
    replace_stop,
    retime,
    sampler,
)
from samoloty_najw_zysk.validation import validate_schedule


def cycle(via="EPKK", a=0, b=25):
    return FlightSchedule((Flight("EPWA", via, a), Flight(via, "EPWA", b)))


def two_leg_max(p, via):
    out = p.routes["EPWA", via].duration_slots
    back = p.routes[via, "EPWA"].duration_slots
    return max(
        score(p, cycle(via, a, b))
        for a in range(p.parameters.horizon_slots)
        for b in range(
            a + out + p.parameters.turnaround_slots,
            p.parameters.horizon_slots - back + 1,
        )
    )


@pytest.mark.parametrize("h", [43, 67, 96])
def test_best_times(tmp_path, h):
    p = make_problem(tmp_path, horizon=h)
    result = retime(p, cycle(), 0, 2)
    assert score(p, result) == two_leg_max(p, "EPKK")
    other = replace_stop(p, cycle(), 0, "EGLL")
    assert score(p, other) == two_leg_max(p, "EGLL")
    assert not validate_schedule(result, p) and not validate_schedule(other, p)


@pytest.mark.parametrize("h", [27, 44, 74, 96, 132])
def test_window_all_ports_matches_dp(tmp_path, h):
    p = make_problem(tmp_path, horizon=h)
    s = cycle(b=12)
    result = rebuild_window(p, s, 0, 2, "EGLL")
    assert not validate_schedule(result, p)
    assert score(p, result) == solve_exact(p).operating_profit_grosz


def test_window_loss_empty_and_midflight_boundaries(tmp_path):
    p = make_problem(tmp_path, horizon=96, fuel_price_grosz_per_liter=10**8)
    assert not rebuild_window(p, cycle(), 0, 2, "EGLL").flights
    p = make_problem(tmp_path, horizon=96)
    s = FlightSchedule(
        (
            Flight("EPWA", "EPKK", 5),
            Flight("EPKK", "EPWA", 18),
            Flight("EPWA", "EGLL", 29),
            Flight("EGLL", "EPWA", 78),
        )
    )
    scope = bounds(p, s, 1, 3)
    assert (scope.origin, scope.destination, scope.ready, scope.deadline) == (
        "EPKK",
        "EGLL",
        15,
        70,
    )
    for result in [retime(p, s, 1, 3), rebuild_window(p, s, 1, 3, "EPWA")]:
        assert not validate_schedule(result, p)
        assert result.flights[0] == s.flights[0] and result.flights[-1] == s.flights[-1]
        assert score(p, result) >= score(p, s)


def test_failed_replacement_and_sparse_routes(tmp_path):
    p = make_problem(tmp_path, horizon=16)
    s = cycle(b=10)
    assert not validate_schedule(s, p)
    assert replace_stop(p, s, 0, "EGLL") is None
    assert replace_stop(p, s, 0, "EPKK") is None
    p = make_problem(tmp_path, horizon=96, maximum_range_km=400)
    assert replace_stop(p, s, 0, "EGLL") is None
    assert not validate_schedule(rebuild_window(p, s, 0, 2, "EGLL"), p)
    with pytest.raises(ValueError):
        retime(p, s, 0, 3)
    with pytest.raises(ValueError):
        sampler("unknown")


def test_best_of_batch_not_first_improvement(tmp_path):
    p = make_problem(tmp_path, horizon=96)
    s = FlightSchedule()
    a = cycle(a=24, b=41)
    b = cycle("EGLL", 24, 41)
    tie = cycle("EGLL", 25, 42)
    assert 0 < score(p, a) < score(p, b) == score(p, tie)
    with patch.object(
        search, "sample_neighbor", side_effect=[a, b, tie, None, tie, a]
    ) as spy:
        r = search.improve(p, s, "empty", 2, 3, random.Random(1))
    assert [call.args[1] for call in spy.call_args_list] == [s, s, s, b, b, b]
    assert r.schedule == b and r.history_grosz == (0, score(p, b), score(p, b))


@pytest.mark.parametrize("mode", MODES)
def test_modes_end_to_end(tmp_path, mode):
    p = make_problem(tmp_path, horizon=192)
    initial = cycle()
    rng = random.Random(44)
    draw = sampler(mode)
    for _ in range(80):
        candidate = draw(p, initial, rng)
        if candidate is not None:
            assert not validate_schedule(candidate, p)
            initial = candidate
    ls = search.optimize(p, 10, 5, 11, moves=mode)
    sa = anneal(p, initial, SAConfig(steps=77), 11, moves=mode, record=True)
    for r in (ls, sa):
        assert not validate_schedule(r.schedule, p)
        assert (
            0
            <= score(p, r.schedule)
            == r.operating_profit_grosz
            <= solve_exact(p).operating_profit_grosz
        )
    assert ls.history_grosz == tuple(sorted(ls.history_grosz))
    assert sa == anneal(p, initial, SAConfig(steps=77), 11, moves=mode, record=True)
    if mode == "classic":
        assert ls == search.optimize(p, 10, 5, 11)
        assert sa == anneal(p, initial, SAConfig(steps=77), 11, record=True)


def test_flag_reaches_both_methods(tmp_path):
    p = make_problem(tmp_path, horizon=96)
    with (
        patch.object(
            sys,
            "argv",
            [
                "cli",
                "--method",
                "all-sa",
                "--moves",
                "window",
                "--sa-steps",
                "20",
                "--iterations",
                "2",
                "--samples",
                "3",
                "--seed",
                "40",
            ],
        ),
        patch.object(cli, "build_problem", return_value=p),
        patch.object(cli, "anneal", wraps=anneal) as sa,
        patch.object(cli, "optimize", wraps=search.optimize) as ls,
        patch.object(cli, "write_results_csv") as export,
    ):
        cli.main()
    assert sa.call_args.kwargs["moves"] == ls.call_args.kwargs["moves"] == "window"
    assert [r.method for r in export.call_args.args[0]] == ["dp", "heuristic", "sa"]
