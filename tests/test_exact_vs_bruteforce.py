"""Weryfikacja 1b: przypadki o znanym optimum.

(1) Instancje skonstruowane tak, że optimum da się policzyć wzorem "na kartce".
(2) Solver DP kontra niezależny brute force na losowych małych instancjach.

Wszystkie testy sprawdzają OBA solvery (DP i brute force), więc jednocześnie
weryfikują samą wyrocznię.
"""
import math

import pytest

from helpers import EQUATOR_AIRPORTS, make_problem
from oracle import brute_force_optimum, random_airports, random_states
from samoloty_najw_zysk.exact import solve_exact
from samoloty_najw_zysk.models import Flight, FlightSchedule
from samoloty_najw_zysk.validation import validate_schedule

# ---------------------------------------------------------------------------
# (1) Instancje o znanym optimum
# ---------------------------------------------------------------------------

# Dwa MAŁE lotniska 0.9 stopnia od siebie na równiku (~100 km): lot trwa 1 slot,
# a trasa jest opłacalna nawet w nocy.
SHORT_PAIR = [
    ("SHAA", "Short A", "medium_airport", 0.0, 0.0),
    ("SHBB", "Short B", "medium_airport", 0.0, 0.9),
]
D_SHORT = 6371.0 * math.radians(0.9)


def hand_short_flight_profit(multiplier: float, passengers: int) -> int:
    """Zysk jednego lotu SHAA<->SHBB policzony ręcznie (aktywność 0, bilety wg wzoru)."""
    hours = D_SHORT / 680
    cost = round(hours * 2400 * 580 + 2 * 140_000 + 120_000 * hours + 50 * D_SHORT)
    price = round((220 + 0.42 * round(D_SHORT, 2)) * (0.85 + 0.20 * multiplier) * 100)
    return passengers * price - cost


NIGHT = hand_short_flight_profit(0.24 * 1.15, 26)   # doba 0, godz. 0-5: 95*0.276 -> 26 pasażerów
PEAK = hand_short_flight_profit(1.35 * 1.15, 147)   # doba 0, godz. 6-9: 95*1.5525 -> 147 pasażerów


def solve_both(problem):
    exact = solve_exact(problem)
    brute_profit, brute_schedule = brute_force_optimum(problem)
    return exact, brute_profit, brute_schedule


def test_hand_profits_are_positive():
    assert NIGHT > 0
    assert PEAK > NIGHT


def test_single_cycle_horizon_forces_unique_optimum(tmp_path):
    # Lot 1 trwa 1 slot, obsługa 8, lot 2 trwa 1 slot => dokładnie 10 slotów.
    # Jedyny niepusty poprawny harmonogram: SHAA->SHBB w slocie 0 i SHBB->SHAA w slocie 9.
    problem = make_problem(tmp_path, rows=SHORT_PAIR, horizon=10)
    assert problem.routes[("SHAA", "SHBB")].duration_slots == 1

    expected = FlightSchedule(
        (Flight("SHAA", "SHBB", 0), Flight("SHBB", "SHAA", 9))
    )
    exact, brute_profit, brute_schedule = solve_both(problem)

    assert exact.schedule == expected
    assert brute_schedule == expected
    assert exact.operating_profit_grosz == 2 * NIGHT
    assert brute_profit == 2 * NIGHT


def test_two_cycles_horizon_forces_unique_optimum(tmp_path):
    # 1+8+1+8+1+8+1 = 28 slotów: cztery loty w slotach 0, 9, 18, 27 (bez luzu).
    # Zyski: trzy loty "nocne" i ostatni w porannym szczycie (slot 27 = godz. 6).
    problem = make_problem(tmp_path, rows=SHORT_PAIR, horizon=28)
    expected = FlightSchedule(
        (
            Flight("SHAA", "SHBB", 0),
            Flight("SHBB", "SHAA", 9),
            Flight("SHAA", "SHBB", 18),
            Flight("SHBB", "SHAA", 27),
        )
    )
    exact, brute_profit, brute_schedule = solve_both(problem)

    assert exact.schedule == expected
    assert brute_schedule == expected
    assert exact.operating_profit_grosz == 3 * NIGHT + PEAK
    assert brute_profit == 3 * NIGHT + PEAK


def test_all_routes_unprofitable_gives_empty_schedule(tmp_path):
    # Trasa 556 km w pierwszych 16 slotach (noc, popyt 26 pasażerów) jest stratna.
    problem = make_problem(tmp_path, rows=EQUATOR_AIRPORTS, horizon=16)
    for market in problem.market.values():
        assert max(market.profit_grosz) < 0

    exact, brute_profit, brute_schedule = solve_both(problem)

    assert exact.schedule == FlightSchedule()
    assert exact.operating_profit_grosz == 0
    assert brute_profit == 0
    assert brute_schedule == FlightSchedule()


# ---------------------------------------------------------------------------
# (2) DP kontra brute force na losowych małych instancjach
# ---------------------------------------------------------------------------

# (liczba lotnisk, horyzont, ziarna). Horyzont dobrany tak, by brute force
# kończył się w ułamku sekundy / kilku sekundach.
RANDOM_CASES = (
    [(2, 30, seed) for seed in range(10)]
    + [(3, 28, seed) for seed in range(30)]
    + [(4, 24, seed) for seed in range(8)]
)


@pytest.mark.parametrize("n, horizon, seed", RANDOM_CASES)
def test_dp_matches_brute_force_on_random_instance(tmp_path, n, horizon, seed):
    rows = random_airports(n, seed)
    problem = make_problem(
        tmp_path,
        rows=rows,
        horizon=horizon,
        turnaround_slots=3,
        states=random_states(rows, seed),
    )

    exact = solve_exact(problem)
    brute_profit, brute_schedule = brute_force_optimum(problem)

    # Zysk optymalny musi być identyczny (harmonogramy mogą się różnić przy remisach).
    assert exact.operating_profit_grosz == brute_profit

    # Oba harmonogramy są poprawne według walidatora (wzajemna kontrola oracle <-> validation).
    assert validate_schedule(exact.schedule, problem) == []
    assert validate_schedule(brute_schedule, problem) == []
    assert exact.operating_profit_grosz >= 0
