"""Test obliczeń używanych przez przycisk SA, bez map internetowych."""

import itertools
import random
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from gui.main_window import MAP_HTML, MainWindow
from gui.sa_dialog import Request, solve, solve_exact_reference
from research.dense_model import dense_problem
from research.sa_grid import FOUR
from samoloty_najw_zysk.annealing import SAConfig, anneal
from samoloty_najw_zysk.exact import solve_exact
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


def test_gui_exact_dp_matches_reference_solver():
    req = Request(100, 1, "EPWA", "profit_time", 60, SAConfig())
    exact, legs = solve_exact_reference(req)
    problem, _ = dense_problem(req.n, req.days)
    problem = replace(problem, hub=req.hub)
    expected = solve_exact(problem)

    assert exact.operating_profit_grosz == expected.operating_profit_grosz
    assert legs == [
        (
            flight.origin,
            flight.destination,
            flight.departure_slot,
            flight.departure_slot
            + problem.routes[flight.origin, flight.destination].duration_slots,
        )
        for flight in exact.schedule.flights
    ]


def test_gui_reports_sa_gap_to_exact_optimum():
    window = SimpleNamespace(sa_profit_grosz=8000, dp_profit_grosz=10000)

    comparison = MainWindow._dp_comparison(window, lambda amount: f"{amount} grosz")

    assert comparison == "\n\nLuka SA do optimum DP\n2000 grosz (20.00%)"


def test_gui_clear_resets_results_and_configuration():
    page = Mock()
    window = SimpleNamespace(
        worker=None,
        dialog=object(),
        req=object(),
        sa_profit_grosz=8000,
        dp_profit_grosz=10000,
        sa_segments=[{"from_code": "EPWA", "to_code": "EPKK"}],
        legs=SimpleNamespace(clear=Mock()),
        info=SimpleNamespace(setText=Mock()),
        web_view=SimpleNamespace(page=Mock(return_value=page)),
    )

    MainWindow.clear_results(window)

    assert window.dialog is None
    assert window.req is None
    assert window.sa_profit_grosz is None
    assert window.dp_profit_grosz is None
    assert window.sa_segments == []
    window.legs.clear.assert_called_once_with()
    window.info.setText.assert_called_once_with(
        "Wyczyszczono. Możesz wprowadzić nowe parametry SA."
    )
    page.runJavaScript.assert_called_once_with("resetMap();")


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
