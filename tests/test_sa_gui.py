"""Test obliczeń używanych przez przycisk SA, bez map internetowych."""

import itertools
import random
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from gui.main_window import MAP_HTML, MainWindow
from gui.sa_dialog import Request, solve
from research.dense_model import dense_problem
from research.sa_grid import FOUR
from samoloty_najw_zysk.annealing import SAConfig, anneal
from samoloty_najw_zysk.models import FlightSchedule
from samoloty_najw_zysk.moves import apply_operator


@pytest.mark.parametrize(
    ("start", "initial", "best"),
    [
        ("profit_time", 274606772, 286344162),
        ("random", 126992127, 228621902),
    ],
)
def test_gui_matches_study(start, initial, best):
    profit, result, legs = solve(
        Request(200, 7, "EPWA", start, 60, SAConfig(weights=FOUR))
    )
    assert (profit, result.operating_profit_grosz) == (initial, best)
    assert legs[0][0] == legs[-1][1] == "EPWA"
    assert all(a[1] == b[0] and a[3] + 8 <= b[2] for a, b in itertools.pairwise(legs))
    assert legs[-1][-1] <= 7 * 96


def test_gui_uses_selected_hub():
    _, _, legs = solve(
        Request(200, 1, "EPKK", "profit_time", 60, SAConfig(steps=50, weights=FOUR))
    )
    assert legs[0][0] == legs[-1][1] == "EPKK"


def test_dense_choice_identical_to_filtered_routes():
    p, _ = dense_problem(100, 1)
    ordinary = replace(p, outgoing=dict(p.outgoing))
    for seed in range(10):
        a, b = random.Random(seed), random.Random(seed)
        plan = FlightSchedule()
        for op in ("loop", "detour", "shift", "remove") * 20:
            candidate = apply_operator(p, plan, a, op)
            assert candidate == apply_operator(ordinary, plan, b, op)
            if candidate is not None:
                plan = candidate
        assert a.getstate() == b.getstate()
    cfg = SAConfig(steps=1200, weights=FOUR)
    assert anneal(p, plan, cfg, 60, record=True) == anneal(
        ordinary, plan, cfg, 60, record=True
    )


def test_clicked_leg_calls_route_highlight():
    page = Mock()
    web_view = SimpleNamespace(page=Mock(return_value=page))
    legs = SimpleNamespace(row=Mock(return_value=3))
    window = SimpleNamespace(web_view=web_view, legs=legs)

    MainWindow.highlight_leg(window, object())

    page.runJavaScript.assert_called_once_with("highlightFlight(3);")
    assert "weight: 8" in MAP_HTML
    assert "dashArray: null" in MAP_HTML
