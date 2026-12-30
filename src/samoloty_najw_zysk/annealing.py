"""Symulowane wyżarzanie na dokładnie tym samym sąsiedztwie co LS."""

import math
import random
from dataclasses import dataclass

from .calculations import schedule_profit_grosz
from .initial import construct_greedy, construct_profit_time
from .models import FlightSchedule, Problem
from .moves import sample_neighbor
from .neighborhoods import sampler
from .validation import validate_schedule
from .weights import checked_weights, weighted_proposal

STARTS = ("empty", "farthest", "profit_cost", "profit_time")
COOLING = ("geometric", "linear", "reciprocal")


@dataclass(frozen=True)
class SAConfig:
    steps: int = 1200
    initial_pln: float = 10_000
    final_pln: float = 100
    cooling: str = "geometric"
    per_level: int = 10
    alpha: float | None = None
    weights: tuple[float, ...] | None = None

    def __post_init__(self):
        if self.weights is not None:
            object.__setattr__(self, "weights", checked_weights(self.weights))
        if any(type(n) is not int or n < 1 for n in (self.steps, self.per_level)):
            raise ValueError(
                "Liczba prób i długość poziomu muszą być dodatnimi liczbami całkowitymi."
            )
        if not 0 < self.final_pln <= self.initial_pln < math.inf:
            raise ValueError("Wymagane 0 < Tk ≤ T0 w PLN.")
        if self.cooling not in COOLING:
            raise ValueError("Nieznany sposób chłodzenia.")
        if self.alpha is not None and (
            self.cooling != "geometric" or not 0 < self.alpha <= 1
        ):
            raise ValueError(
                "Współczynnik 0 < alpha ≤ 1 dotyczy tylko chłodzenia geometrycznego."
            )

    def temperature(self, index: int) -> float:
        """Indeks od zera. Każda próba, także niewykonalna, zużywa część budżetu."""
        if not 0 <= index < self.steps:
            raise IndexError(index)
        level = index // self.per_level
        last = (self.steps - 1) // self.per_level
        if level == 0:
            return self.initial_pln
        if self.alpha is not None:
            return max(self.final_pln, self.initial_pln * self.alpha**level)
        if level == last:
            return self.final_pln
        u = level / last
        if self.cooling == "linear":
            return (1 - u) * self.initial_pln + u * self.final_pln
        if self.cooling == "reciprocal":
            return 1 / ((1 - u) / self.initial_pln + u / self.final_pln)
        return self.initial_pln * (self.final_pln / self.initial_pln) ** u


@dataclass(frozen=True)
class Step:
    step: int
    temperature_pln: float
    candidate_grosz: int | None
    delta_grosz: int | None
    probability: float | None
    draw: float | None
    decision: str
    current_grosz: int
    best_grosz: int
    operator: str | None = None


@dataclass(frozen=True)
class SAResult:
    schedule: FlightSchedule
    operating_profit_grosz: int
    final_grosz: int
    invalid: int
    unchanged: int
    improved: int
    tied: int
    worse: int
    accepted_worse: int
    best_step: int
    trace: tuple[Step, ...]


def initial_schedule(problem: Problem, name: str) -> FlightSchedule:
    if name == "empty":
        return FlightSchedule()
    if name == "profit_time":
        return construct_profit_time(problem)
    return construct_greedy(problem, name)


def acceptance_probability(delta_grosz: int, temperature_pln: float) -> float:
    """Dla straty sprowadź kwotę do PLN przed podzieleniem przez temperaturę."""
    if not 0 < temperature_pln < math.inf:
        raise ValueError("Temperatura musi być dodatnia i skończona.")
    return 1.0 if delta_grosz >= 0 else math.exp((delta_grosz / 100) / temperature_pln)


def anneal(
    problem: Problem,
    start: FlightSchedule,
    config: SAConfig = SAConfig(),
    seed: int | None = None,
    *,
    record: bool = False,
    moves: str = "classic",
) -> SAResult:
    """Zwróć najlepszy plan, wliczając do porównania pusty plan o wartości zero."""
    if errors := validate_schedule(start, problem):
        raise ValueError("Niepoprawny start. " + " ".join(errors))
    if config.weights is not None and moves != "classic":
        raise ValueError("Wybierz albo zestaw ruchów, albo wagi SA.")
    neighbor = sample_neighbor if moves == "classic" else sampler(moves)
    rng = random.Random(seed)
    current = start
    score = schedule_profit_grosz(problem, current)
    best = current if score > 0 else FlightSchedule()
    high = max(0, score)
    best_step = invalid = unchanged = improved = tied = worse = accepted_worse = 0
    trace = []
    if record:
        trace.append(
            Step(0, config.initial_pln, None, None, None, None, "start", score, high)
        )

    for i in range(config.steps):
        temperature = config.temperature(i)
        operator = None
        if config.weights is None:
            candidate = neighbor(problem, current, rng)
        else:
            operator, candidate = weighted_proposal(problem, current, rng, config.weights)
        value = delta = probability = draw = None
        if candidate is None:
            invalid += 1
            decision = "invalid"
        elif candidate == current:
            unchanged += 1
            decision = "unchanged"
        else:
            value = schedule_profit_grosz(problem, candidate)
            delta = value - score
            probability = acceptance_probability(delta, temperature)
            if delta < 0:
                worse += 1
                draw = rng.random()
                accept = draw < probability
                accepted_worse += int(accept)
                decision = "accept_worse" if accept else "reject"
            else:
                accept = True
                improved += int(delta > 0)
                tied += int(delta == 0)
                decision = "improve" if delta > 0 else "tie"
            if accept:
                current, score = candidate, value
                if score > high:
                    best, high, best_step = current, score, i + 1
        if record:
            trace.append(
                Step(
                    i + 1,
                    temperature,
                    value,
                    delta,
                    probability,
                    draw,
                    decision,
                    score,
                    high,
                    operator,
                )
            )

    if validate_schedule(best, problem) or schedule_profit_grosz(problem, best) != high:
        raise RuntimeError("Niespójny wynik wyżarzania.")
    return SAResult(
        best,
        high,
        score,
        invalid,
        unchanged,
        improved,
        tied,
        worse,
        accepted_worse,
        best_step,
        tuple(trace),
    )
