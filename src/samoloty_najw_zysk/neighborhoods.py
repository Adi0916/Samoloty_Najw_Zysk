"""Opcjonalne ruchy lokalne. Zamrażamy oba końce fragmentu i godziny poza nim."""

import random
from dataclasses import dataclass

from .models import Flight, FlightSchedule, Problem
from .moves import sample_neighbor

MODES = ("classic", "retime", "replace", "window", "smart")


@dataclass(frozen=True, slots=True)
class Span:
    origin: str
    destination: str
    ready: int
    deadline: int


def bounds(p: Problem, s: FlightSchedule, i: int, j: int) -> Span:
    """Przedział lotów [i,j). Deadline jest czasem ostatniego lądowania."""
    if not 0 <= i < j <= len(s):
        raise ValueError("Oczekiwano niepustego przedziału lotów [i,j).")
    flights = s.flights
    turn = p.parameters.turnaround_slots
    ready = 0
    if i:
        f = flights[i - 1]
        ready = (
            f.departure_slot + p.routes[f.origin, f.destination].duration_slots + turn
        )
    deadline = (
        flights[j].departure_slot - turn if j < len(s) else p.parameters.horizon_slots
    )
    return Span(flights[i].origin, flights[j - 1].destination, ready, deadline)


def _fit(p: Problem, span: Span, ports: tuple[str, ...]) -> tuple[Flight, ...] | None:
    """Dla ustalonej trasy wybierz najlepsze czasy w O(liczba lotów × (luz + 1))."""
    turn = p.parameters.turnaround_slots
    t = span.ready
    legs = []
    for a, b in zip(ports, ports[1:]):
        route = p.routes.get((a, b))
        if route is None:
            return None
        legs.append((a, b, t, p.market[a, b].profit_grosz))
        t += route.duration_slots + turn
    slack = span.deadline - (t - turn)
    if slack < 0:
        return None
    # Łączne opóźnienie może tylko rosnąć. Maksimum sufiksu obejmuje też czekanie.
    future = [0] * (slack + 1)
    choices = []
    for _, _, first, scores in reversed(legs):
        pick = [0] * (slack + 1)
        value = None
        for delay in range(slack, -1, -1):
            candidate = scores[first + delay] + future[delay]
            if value is None or candidate >= value:
                value = candidate
                chosen = delay
            future[delay] = value
            pick[delay] = chosen
        choices.append(pick)
    delay = 0
    result = []
    for (a, b, first, _), pick in zip(legs, reversed(choices)):
        delay = pick[delay]
        result.append(Flight(a, b, first + delay))
    return tuple(result)


def retime(p: Problem, s: FlightSchedule, i: int, j: int) -> FlightSchedule:
    """Zachowaj kolejność portów, rozłóż oczekiwanie między loty."""
    span = bounds(p, s, i, j)
    ports = (span.origin,) + tuple(f.destination for f in s.flights[i:j])
    block = _fit(p, span, ports)
    if block is None:
        raise ValueError("Pierwotna trasa nie mieści się w oknie.")
    return FlightSchedule(s.flights[:i] + block + s.flights[j:])


def replace_stop(
    p: Problem, s: FlightSchedule, i: int, via: str
) -> FlightSchedule | None:
    """Zamień A–B–C na A–X–C. Znajdź najlepsze wykonalne terminy obu lotów."""
    span = bounds(p, s, i, i + 2)
    if s.flights[i].destination == via:
        return None
    block = _fit(p, span, (span.origin, via, span.destination))
    if block is None:
        return None
    return FlightSchedule(s.flights[:i] + block + s.flights[i + 2 :])


def rebuild_window(
    p: Problem, s: FlightSchedule, i: int, j: int, via: str
) -> FlightSchedule:
    """Lokalne DP na portach fragmentu i jednym dodatkowym porcie, z dowolną liczbą lotów."""
    span = bounds(p, s, i, j)
    turn = p.parameters.turnaround_slots
    width = span.deadline - span.ready
    ports = tuple(
        dict.fromkeys([span.origin, *(f.destination for f in s.flights[i:j]), via])
    )
    idx = {a: k for k, a in enumerate(ports)}
    target = idx[span.destination]
    edges = [
        [
            (idx[b], r.duration_slots, p.market[a, b].profit_grosz)
            for b in ports
            if (r := p.routes.get((a, b))) is not None
        ]
        for a in ports
    ]
    values = [[None] * (width + turn + 1) for _ in ports]
    actions = [[None] * width for _ in ports]
    # Obsługa po lądowaniu na końcu okna jest już zarezerwowana w bounds.
    values[target][width:] = [0] * (turn + 1)
    for t in range(width - 1, -1, -1):
        for a, out in enumerate(edges):
            value = values[a][t + 1]
            for b, duration, z in out:
                end = t + duration
                if end > width:
                    continue
                rest = values[b][end + turn]
                if rest is None:
                    continue
                total = z[span.ready + t] + rest
                if value is None or total > value:
                    value = total
                    actions[a][t] = (b, end + turn)
            values[a][t] = value
    a = idx[span.origin]
    if values[a][0] is None:
        raise ValueError("Brak możliwości zamknięcia fragmentu.")
    t = 0
    result = []
    while t < width:
        action = actions[a][t]
        if action is None:
            t += 1
        else:
            b, next_t = action
            result.append(Flight(ports[a], ports[b], span.ready + t))
            a, t = b, next_t
    return FlightSchedule(s.flights[:i] + tuple(result) + s.flights[j:])


def choose_move(mode: str, rng: random.Random) -> str:
    if mode == "classic":
        return mode
    if mode == "smart":
        return rng.choice(("classic", "retime", "replace", "window"))
    if mode not in MODES:
        raise ValueError(f"Nieznany zestaw ruchów: {mode}")
    return rng.choice(("classic", mode))


def propose(
    p: Problem, s: FlightSchedule, rng: random.Random, move: str
) -> FlightSchedule | None:
    if move == "classic" or len(s) < 2:
        return sample_neighbor(p, s, rng)
    if move == "retime":
        count = rng.randint(2, min(len(s), 6))
        i = rng.randrange(len(s) - count + 1)
        return retime(p, s, i, i + count)
    if move not in ("replace", "window"):
        raise ValueError(f"Nieznany ruch: {move}")
    count = 2 if move == "replace" else rng.randint(2, min(len(s), 4))
    i = rng.randrange(len(s) - count + 1)
    out = p.outgoing[s.flights[i].origin]
    via = rng.choice(out).destination
    if move == "replace":
        return replace_stop(p, s, i, via)
    return rebuild_window(p, s, i, i + count, via)


def sampler(mode):
    """Zwróć funkcję o tym samym interfejsie co moves.sample_neighbor."""
    if mode not in MODES:
        raise ValueError(f"Nieznany zestaw ruchów: {mode}")
    if mode == "classic":
        return sample_neighbor

    def draw(p, s, rng):
        return propose(p, s, rng, choose_move(mode, rng))

    return draw
