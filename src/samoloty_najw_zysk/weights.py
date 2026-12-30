"""Jawne wagi siedmiu ruchów SA. Nie ma ponownego losowania po błędzie."""

import math
import random

from .models import FlightSchedule, Problem
from .moves import CLASSIC, apply_operator
from .neighborhoods import propose

OPERATORS = (*CLASSIC, "retime", "replace", "window")


def checked_weights(values) -> tuple[float, ...]:
    weights = tuple(float(v) for v in values)
    if len(weights) != len(OPERATORS):
        raise ValueError("Podaj siedem wag w kolejności " + ", ".join(OPERATORS))
    if any(v < 0 or not math.isfinite(v) for v in weights):
        raise ValueError("Wagi muszą być nieujemne i skończone.")
    if not 0 < sum(weights) < math.inf:
        raise ValueError("Suma wag musi być dodatnia i skończona.")
    return weights


def add_weights_argument(parser):
    parser.add_argument(
        "--sa-weights",
        nargs=len(OPERATORS),
        type=float,
        metavar=OPERATORS,
        help="Względne wagi ruchów SA. Zero wyłącza ruch. Niewykonalna próba przepada.",
    )


def weighted_proposal(
    problem: Problem,
    plan: FlightSchedule,
    rng: random.Random,
    weights: tuple[float, ...],
) -> tuple[str, FlightSchedule | None]:
    move = rng.choices(OPERATORS, weights=weights, k=1)[0]
    if move in CLASSIC:
        return move, apply_operator(problem, plan, rng, move)
    # propose dla krótkich planów domyślnie używa klasyki. Tu waga 0 jest wiążąca.
    if len(plan) < 2:
        return move, None
    return move, propose(problem, plan, rng, move)


def weighted_sampler(weights):
    """Udostępnia LS ten sam rozkład losowania co w badaniu SA."""
    fixed = checked_weights(weights)

    def draw(problem, plan, rng):
        return weighted_proposal(problem, plan, rng, fixed)[1]

    return draw
