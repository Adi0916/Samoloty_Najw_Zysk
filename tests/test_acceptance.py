"""Kontrola bariery i odtworzenia serii temperaturowych."""

from collections import Counter

import pytest
from test_move_results import read

from research.barrier import barrier, run
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.exact import solve_exact
from samoloty_najw_zysk.neighborhoods import replace_stop


def test_barrier_path():
    p, start = barrier()
    bridge = replace_stop(p, start, 0, "X")
    best = replace_stop(p, bridge, 1, "Y")
    assert replace_stop(p, start, 1, "Y") is None
    assert [schedule_profit_grosz(p, s) for s in (start, bridge, best)] == [
        10000,
        9000,
        16000,
    ]
    assert solve_exact(p).schedule == best


def test_barrier_replay():
    rows = run()
    assert [{k: str(v) for k, v in row.items()} for row in rows] == read("barrier")
    assert all(not r["hit"] for r in rows if r["t0"] < 0.001)
    assert any(r["hit"] for r in rows)
    assert all(0 < r["first_loss"] < r["best_step"] for r in rows if r["hit"])


@pytest.mark.parametrize("case", ["200x7", "1000x30"])
@pytest.mark.parametrize("prefix", ["", "random-"])
def test_acceptance(case, prefix):
    rows = read(prefix + "acceptance-" + case)
    modes = ["window"] if prefix else ["classic", "replace", "window"]
    counts = Counter((r["mode"], r["setting"], int(r["seed"])) for r in rows)
    assert counts == {
        (m, s, i): 1
        for m in modes
        for s in ("cold", "base", "hot", "pulse")
        for i in range(30, 60)
    }
    temps = {(r["seed"], r["t0"]): r for r in read("temperature") if r["case"] == case}
    for r in rows:
        assert 0 <= int(r["accepted"]) <= int(r["worse"]) <= 1200
        assert (int(r["first_loss_step"]) > 0) == bool(int(r["accepted"]))
        assert float(r["end_drawdown_pln"]) >= 0
        if r["setting"] == "cold":
            assert int(r["accepted"]) == 0
        if not prefix and r["mode"] == "window" and r["setting"] != "pulse":
            t = {"cold": "1e-05", "base": "10000", "hot": "50000"}[r["setting"]]
            ref = temps[r["seed"], t]
            assert r["profit_grosz"] == ref["profit_grosz"]
            assert r["accepted"] == ref["accepted_worse"]
