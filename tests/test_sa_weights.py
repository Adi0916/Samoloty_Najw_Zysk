"""Izolacja operatorów, walidacja parametrów i integracja z CLI."""

import random
import sys
from unittest.mock import patch

import pytest
from helpers import make_problem

from research.sa_grid import MAIN, SINGLES
from samoloty_najw_zysk import cli
from samoloty_najw_zysk.annealing import SAConfig, anneal
from samoloty_najw_zysk.exact import solve_exact
from samoloty_najw_zysk.models import FlightSchedule
from samoloty_najw_zysk.validation import validate_schedule
from samoloty_najw_zysk.weights import OPERATORS, weighted_proposal


@pytest.mark.parametrize(
    "bad",
    [
        (),
        (0,) * 7,
        (1,) * 6,
        (1,) * 8,
        (-1,) * 7,
        (float("nan"),) * 7,
        (float("inf"),) * 7,
        (1e308,) * 7,
    ],
)
def test_bad_weights(bad):
    with pytest.raises(ValueError):
        SAConfig(weights=bad)


@pytest.mark.parametrize("move", OPERATORS)
def test_no_hidden_fallback(tmp_path, move):
    p = make_problem(tmp_path, horizon=96)
    cfg = SAConfig(steps=50, weights=SINGLES[move])
    r = anneal(p, FlightSchedule(), cfg, 60, record=True)
    assert {x.operator for x in r.trace[1:]} == {move}
    if move != "loop":
        assert r.invalid == 50
        assert r.schedule == FlightSchedule()
    else:
        assert r.invalid < 50
    assert not validate_schedule(r.schedule, p)


@pytest.mark.parametrize("move", OPERATORS)
def test_single_operator(tmp_path, move):
    p = make_problem(tmp_path, horizon=192)
    optimum = solve_exact(p)
    cfg = SAConfig(steps=140, weights=SINGLES[move])
    r = anneal(p, optimum.schedule, cfg, 60, record=True)
    assert r.operating_profit_grosz == optimum.operating_profit_grosz
    assert r == anneal(p, optimum.schedule, cfg, 60, record=True)
    assert all(x.operator == move for x in r.trace[1:])
    if move in ("window", "retime"):
        assert not r.worse
    assert not validate_schedule(r.schedule, p)


def test_scaling_and_immutable_config(tmp_path):
    p = make_problem(tmp_path, horizon=192)
    weights = list(MAIN)
    cfg = SAConfig(steps=1000, weights=weights)
    weights[-1] = 0
    assert cfg.weights == MAIN
    a = anneal(p, FlightSchedule(), cfg, 12, record=True)
    b = anneal(
        p,
        FlightSchedule(),
        SAConfig(steps=1000, weights=[2 * x for x in MAIN]),
        12,
        record=True,
    )
    assert a == b
    assert 430 < sum(x.operator == "window" for x in a.trace) < 570
    with pytest.raises(ValueError):
        anneal(p, FlightSchedule(), cfg, 12, moves="smart")


def test_weighted_dispatch(tmp_path):
    p = make_problem(tmp_path, horizon=96)
    rng = random.Random(22)
    cfg = SAConfig(weights=(0, 0, 0, 0, 0, 1, 3))
    draws = [
        weighted_proposal(p, FlightSchedule(), rng, cfg.weights)[0]
        for _ in range(10000)
    ]
    assert set(draws) == {"replace", "window"}
    assert 7250 < draws.count("window") < 7750


@pytest.mark.parametrize(
    "args",
    [
        ["--method", "sa", "--sa-weights", "1"],
        ["--method", "sa", "--sa-weights", *(["0"] * 7)],
        ["--method", "sa", "--moves", "window", "--sa-weights", *(["1"] * 7)],
        ["--method", "dp", "--sa-weights", *(["1"] * 7)],
    ],
)
def test_cli_rejects_before_network(args):
    with (
        patch.object(sys, "argv", ["cli", *args]),
        patch.object(cli, "build_problem") as build,
    ):
        with pytest.raises(SystemExit) as exc:
            cli.main()
        assert exc.value.code == 2
        build.assert_not_called()


def test_cli_passes_weights(tmp_path):
    p = make_problem(tmp_path, horizon=96)
    args = ["cli", "--method", "sa", "--sa-steps", "9", "--sa-weights", *map(str, MAIN)]
    with (
        patch.object(sys, "argv", args),
        patch.object(cli, "build_problem", return_value=p),
        patch.object(cli, "write_results_csv"),
        patch.object(cli, "anneal", wraps=anneal) as sa,
    ):
        cli.main()
        assert sa.call_args.args[2].weights == MAIN


def test_ls_uses_same_weights(tmp_path):
    from samoloty_najw_zysk.search import improve

    p = make_problem(tmp_path, horizon=96)
    for name in ("shift", "window", "replace", "remove", "detour", "retime"):
        result = improve(
            p,
            FlightSchedule(),
            "empty",
            10,
            10,
            random.Random(60),
            weights=SINGLES[name],
        )
        assert result.history_grosz == (0,) * 11
    with pytest.raises(ValueError):
        improve(p, FlightSchedule(), "empty", moves="smart", weights=MAIN)
