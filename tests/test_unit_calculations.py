"""Weryfikacja 1a: małe instancje i "ręczna symulacja".

Oczekiwane wartości liczone są NIEZALEŻNIE od kodu produkcyjnego (wzory z
treści zadania wpisane wprost), tak jak zrobiłby to człowiek na kartce.
Tabelę "krok ręczny vs program" do sprawozdania można zbudować z tych asercji.
"""
import math

import pytest

from helpers import EQUATOR_AIRPORTS, make_problem
from samoloty_najw_zysk.calculations import (
    build_market_data,
    great_circle_distance_coordinates_km,
    market_multiplier,
    monthly_result_grosz,
    schedule_profit_grosz,
)
from samoloty_najw_zysk.models import Flight, FlightSchedule, Parameters, Route
from samoloty_najw_zysk.validation import validate_route, validate_schedule

R = 6371.0
D = R * math.radians(5)  # ręcznie: ~555.97 km


# ---------- odręczne wyliczenia dla trasy EQAA -> EQBB ----------

def hand_cost_grosz() -> int:
    hours = D / 680
    fuel = hours * 2400 * 580
    airports = 225_000 + 225_000  # dwa large_airport
    other = 120_000 * hours + 50 * D
    return round(fuel + airports + other)


def hand_ticket_price_grosz(multiplier: float) -> int:
    base = 220 + 0.42 * round(D, 2)
    return round(base * (0.85 + 0.20 * multiplier) * 100)


@pytest.fixture
def problem(tmp_path):
    return make_problem(tmp_path, rows=EQUATOR_AIRPORTS, horizon=200)


# ---------- geometria ----------

def test_distance_on_equator_matches_arc_length():
    assert great_circle_distance_coordinates_km(0, 0, 0, 5) == pytest.approx(D, rel=1e-9)


def test_distance_is_symmetric_and_zero_for_same_point():
    a = great_circle_distance_coordinates_km(52.17, 20.97, 51.47, -0.45)
    b = great_circle_distance_coordinates_km(51.47, -0.45, 52.17, 20.97)
    assert a == pytest.approx(b)
    assert great_circle_distance_coordinates_km(10, 10, 10, 10) == 0


def test_antipodal_distance_is_half_circumference():
    assert great_circle_distance_coordinates_km(0, 0, 0, 180) == pytest.approx(
        math.pi * R
    )
    assert great_circle_distance_coordinates_km(90, 0, -90, 0) == pytest.approx(
        math.pi * R
    )


def test_distance_across_antimeridian_is_short():
    # 179E i -179E to 2 stopnie, nie 358
    d = great_circle_distance_coordinates_km(0, 179, 0, -179)
    assert d == pytest.approx(R * math.radians(2))


# ---------- parametry trasy ----------

def test_route_parameters_match_hand_calculation(problem):
    route = problem.routes[("EQAA", "EQBB")]
    assert route.distance_km == pytest.approx(D)
    # 555.97/680 = 0.8176 h; /0.25 h = 3.27 -> ceil = 4 slotów
    assert route.duration_slots == 4
    assert route.variable_cost_grosz == hand_cost_grosz()
    assert route.airport_activity == 0
    assert validate_route(route, problem) == []


def test_all_pairs_within_range_create_routes(problem):
    assert set(problem.routes) == {("EQAA", "EQBB"), ("EQBB", "EQAA")}


# ---------- popyt, cena, zysk (slot po slocie) ----------

@pytest.mark.parametrize(
    "slot, multiplier, passengers",
    [
        (0, 0.24 * 1.15, 26),    # doba 0, godz. 0: 95 * 0.276   = 26.22   -> 26
        (28, 1.35 * 1.15, 147),  # doba 0, godz. 7: 95 * 1.5525  = 147.49  -> 147
        (124, 1.35 * 0.95, 122), # doba 1, godz. 7: 95 * 1.2825  = 121.84  -> 122
    ],
)
def test_market_multiplier_and_demand_by_hand(problem, slot, multiplier, passengers):
    assert market_multiplier(slot) == pytest.approx(multiplier)
    market = problem.market[("EQAA", "EQBB")]
    assert market.demand[slot] == passengers
    assert market.ticket_price_grosz[slot] == hand_ticket_price_grosz(multiplier)
    assert market.profit_grosz[slot] == (
        passengers * hand_ticket_price_grosz(multiplier) - hand_cost_grosz()
    )


def test_demand_is_capped_by_aircraft_capacity():
    route = Route("A", "B", 500.0, 3, 1_000_000, airport_activity=100)
    market = build_market_data(route, 96, Parameters())
    slot = 28  # godz. szczytu
    # base_demand = 95 + min(60, 100) = 155; 155*1.5525 = 240.6 > 180
    assert market.demand[slot] == 241
    served = min(180, market.demand[slot])
    assert market.profit_grosz[slot] == (
        served * market.ticket_price_grosz[slot] - route.variable_cost_grosz
    )


def test_activity_bonus_is_limited_to_60():
    low = build_market_data(Route("A", "B", 500.0, 3, 0, 60), 96, Parameters())
    high = build_market_data(Route("A", "B", 500.0, 3, 0, 5000), 96, Parameters())
    assert low.demand == high.demand


# ---------- harmonogram: ręcznie ułożony cykl A->B->A ----------

def test_round_trip_profit_and_validity_by_hand(problem):
    # Lot 1: slot 0, trwa 4 -> ląduje w 4, obsługa 8 -> gotowy w 12.
    # Lot 2: slot 12, trwa 4 -> ląduje w 16 (<= 200).
    schedule = FlightSchedule(
        (Flight("EQAA", "EQBB", 0), Flight("EQBB", "EQAA", 12))
    )
    assert validate_schedule(schedule, problem) == []

    # Sloty 0 i 12: doba 0, godz. 0 i 3 -> oba mnożnik 0.276 -> 26 pasażerów.
    one_flight = 26 * hand_ticket_price_grosz(0.276) - hand_cost_grosz()
    assert schedule_profit_grosz(problem, schedule) == 2 * one_flight
    assert (
        monthly_result_grosz(problem, schedule)
        == 2 * one_flight - problem.parameters.crew_cost_grosz
    )


def test_empty_schedule_is_valid_and_has_zero_profit(problem):
    empty = FlightSchedule()
    assert validate_schedule(empty, problem) == []
    assert schedule_profit_grosz(problem, empty) == 0


# ---------- ręcznie ułożone harmonogramy NIEPOPRAWNE ----------

@pytest.mark.parametrize(
    "flights, fragment",
    [
        # drugi lot w slocie 11 < 12 (obsługa naziemna niedokończona)
        ((Flight("EQAA", "EQBB", 0), Flight("EQBB", "EQAA", 11)), "obsługi naziemnej"),
        # koniec poza bazą
        ((Flight("EQAA", "EQBB", 0),), "kończyć się w bazie"),
        # pierwszy lot nie z bazy
        ((Flight("EQBB", "EQAA", 0),), "rozpoczyna się w"),
        # lądowanie po horyzoncie (horyzont = 200)
        ((Flight("EQAA", "EQBB", 198), Flight("EQBB", "EQAA", 210)), "horyzont"),
        # trasa spoza grafu
        ((Flight("EQAA", "XXXX", 0),), "spoza grafu"),
    ],
)
def test_hand_built_invalid_schedules_are_rejected(problem, flights, fragment):
    errors = validate_schedule(FlightSchedule(flights), problem)
    assert errors, "harmonogram powinien być odrzucony"
    assert any(fragment in error for error in errors), errors
