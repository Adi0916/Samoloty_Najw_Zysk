import random
from dataclasses import dataclass

from .calculations import schedule_profit_grosz
from .initial import construct_greedy, construct_profit_time
from .models import FlightSchedule, Problem
from .moves import sample_neighbor
from .neighborhoods import sampler
from .weights import weighted_sampler


@dataclass(frozen=True)
class SearchResult:
    schedule: FlightSchedule
    operating_profit_grosz: int
    start_name: str
    history_grosz: tuple[int, ...]


def improve(
    problem: Problem,
    start: FlightSchedule,
    start_name: str,
    iterations: int = 600,
    neighbor_samples: int = 24,
    rng: random.Random | None = None,
    *,
    moves: str = "classic",
    weights: tuple[float, ...] | None = None,
) -> SearchResult:
    if iterations < 0:
        raise ValueError("Liczba iteracji nie może być ujemna.")
    if neighbor_samples < 1:
        raise ValueError("Liczba próbek sąsiedztwa musi być dodatnia.")

    neighbor = sample_neighbor if moves == "classic" else sampler(moves)
    if weights is not None:
        if moves != "classic":
            raise ValueError("Wybierz albo zestaw ruchów, albo wagi LS.")
        neighbor = weighted_sampler(weights)
    random_source = rng or random.Random()
    current = start
    current_profit = schedule_profit_grosz(problem, current)
    history = [current_profit]

    for _ in range(iterations):
        best_neighbor = current
        best_profit = current_profit

        for _ in range(neighbor_samples):
            candidate = neighbor(problem, current, random_source)
            if candidate is None:
                continue
            candidate_profit = schedule_profit_grosz(problem, candidate)
            if candidate_profit > best_profit:
                best_neighbor = candidate
                best_profit = candidate_profit

        current = best_neighbor
        current_profit = best_profit
        history.append(current_profit)

    return SearchResult(
        schedule=current,
        operating_profit_grosz=current_profit,
        start_name=start_name,
        history_grosz=tuple(history),
    )


def optimize(
    problem: Problem,
    iterations: int = 600,
    neighbor_samples: int = 24,
    seed: int | None = None,
    *,
    moves: str = "classic",
) -> SearchResult:
    if not problem.outgoing[problem.hub]:
        return SearchResult(FlightSchedule(), 0, "empty", (0,))

    starts = (
        ("empty", FlightSchedule()),
        ("farthest", construct_greedy(problem, "farthest")),
        ("profit_cost", construct_greedy(problem, "profit_cost")),
        ("profit_time", construct_profit_time(problem)),
    )
    rng = random.Random(seed)
    results = [
        improve(
            problem,
            schedule,
            name,
            iterations=iterations,
            neighbor_samples=neighbor_samples,
            rng=rng,
            moves=moves,
        )
        for name, schedule in starts
    ]
    return max(results, key=lambda result: result.operating_profit_grosz)
