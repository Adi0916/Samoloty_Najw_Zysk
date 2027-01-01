"""Kontrola ciągłości i powtarzalności losowego startu."""

from collections import defaultdict

import pytest
from helpers import make_problem
from test_move_results import read

from research.random_profile import random_profile
from samoloty_najw_zysk.validation import validate_schedule


@pytest.mark.parametrize("horizon", [1, 15, 96, 672, 2880])
def test_random_start(tmp_path, horizon):
    p = make_problem(tmp_path, horizon=horizon)
    plans = set()
    for seed in range(30):
        plan = random_profile(p, seed)
        assert not validate_schedule(plan, p)
        assert plan == random_profile(p, seed)
        plans.add(plan)
    if horizon >= 96:
        assert len(plans) > 1
        assert all(len(s) >= 2 for s in plans)
    if horizon == 1:
        assert all(not len(s) for s in plans)


def test_same_profile_for_each_method():
    plans, results = defaultdict(list), defaultdict(list)
    for r in read("starts"):
        plans[r["case"], r["seed"]].append(r)
    for r in read("random"):
        results[r["case"], r["seed"]].append(r)
    assert len(plans) == 180
    assert plans.keys() == results.keys()
    for (case, seed), plan in plans.items():
        horizon = int(case.split("x")[1]) * 96
        port, ready, score = "EPWA", 0, 0
        for i, f in enumerate(plan, 1):
            assert int(f["index"]) == i
            assert int(f["profile_seed"]) == 100000 + int(seed)
            assert f["origin"] == port != f["destination"]
            t = int(f["departure"])
            assert ready <= t <= ready + 32
            assert t < int(f["arrival"]) <= horizon
            port, ready = f["destination"], int(f["arrival"]) + 8
            score += int(f["profit_grosz"])
        assert port == "EPWA"
        group = results[case, seed]
        assert len(group) == len({(r["method"], r["mode"]) for r in group}) == 10
        for r in group:
            assert int(r["start_flights"]) == len(plan)
            assert int(r["profile_seed"]) == 100000 + int(seed)
            assert int(r["initial_grosz"]) == score
            assert int(r["attempts"]) == 1200
