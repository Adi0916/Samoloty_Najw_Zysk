"""Badania pełnych grafów. Tylko narzędzia pomiarowe, bez zmian w aplikacji."""

from dataclasses import dataclass

import numpy as np

from samoloty_najw_zysk import calculations as calc
from samoloty_najw_zysk.data_loader import _read_airports
from samoloty_najw_zysk.exact import ExactSolution
from samoloty_najw_zysk.models import Flight, FlightSchedule, Parameters, Problem, Route
from samoloty_najw_zysk.validation import validate_schedule

from .dense_snapshot import SIZES, SNAPSHOT
from .sa_analysis import read


@dataclass(slots=True)
class Payoff:
    """Widok sekwencji profit_grosz. Łącznie osiem wartości na kierunek."""

    amounts: tuple
    periods: tuple

    @property
    def profit_grosz(self):
        return self

    def __getitem__(self, slot):
        return self.amounts[self.periods[slot]]


class Market(dict):
    """Przechowuje w pamięci podręcznej tylko odczytane wiersze zysku."""

    def __init__(self, codes, values, periods):
        super().__init__()
        self.lookup = {code: i for i, code in enumerate(codes)}
        self.payoffs = values
        self.periods = periods

    def __missing__(self, key):
        a, b = key
        if a == b:
            raise KeyError(key)
        row = Payoff(
            tuple(self.payoffs[:, self.lookup[a], self.lookup[b]].tolist()),
            self.periods,
        )
        if len(self) >= 65536:
            self.clear()
        self[key] = row
        return row


class CompleteOutgoing(dict):
    """Losowanie jak z posortowanej listy po wykluczeniu obu końców."""

    def __init__(self, outgoing):
        super().__init__((a, tuple(v)) for a, v in outgoing.items())
        self.codes = tuple(outgoing)
        self.index = {a: i for i, a in enumerate(self.codes)}

    def draw_via(self, a, b, rng):
        i, j = sorted((self.index[a], self.index[b]))
        size = len(self) - 1 - int(i != j)
        if not size:
            return None
        k = rng.randrange(size)
        k += k >= i
        if i != j and k >= j:
            k += 1
        return self.codes[k]


def dense_problem(n, days, path=SNAPSHOT):
    """Dane w porządku ICAO gwarantują takie samo rozstrzyganie remisów jak outgoing."""
    if n not in SIZES or days not in (1, 7, 30):
        raise ValueError("Nieobsługiwany rozmiar doświadczenia.")
    p = Parameters(horizon_slots=96 * days)
    data = read(path)[:n]
    if len(data) != n:
        raise ValueError("Za mało portów.")
    activity = {r["icao_code"]: int(r[f"ground_{n}"]) for r in data}
    all_ports = _read_airports(path)
    codes = sorted(activity)
    airports = {a: all_ports[a] for a in codes}
    routes = {}
    outgoing = {a: [] for a in codes}
    fare = np.zeros((n, n), dtype=np.float64)
    costs = np.zeros((n, n), dtype=np.int64)
    demand = np.zeros((n, n), dtype=np.int64)
    travel = np.zeros((n, n), dtype=np.int32)
    for i, a in enumerate(codes):
        for j in range(i + 1, n):
            b = codes[j]
            d = calc.great_circle_distance_km(airports[a], airports[b])
            if not 0 < d <= p.maximum_range_km:
                raise ValueError(f"{a}-{b} poza zasięgiem, graf niepełny.")
            duration = calc.flight_duration_slots(d, p)
            cost = calc.route_variable_cost_grosz(airports[a], airports[b], d, p)
            count = activity[a] + activity[b]
            for origin, dest in ((a, b), (b, a)):
                r = Route(origin, dest, d, duration, cost, count)
                routes[origin, dest] = r
                outgoing[origin].append(r)
            travel[i, j] = travel[j, i] = duration
            costs[i, j] = costs[j, i] = cost
            demand[i, j] = demand[j, i] = 95 + min(60, count)
            fare[i, j] = fare[j, i] = 220 + 0.42 * round(d, 2)
    if len(routes) != n * (n - 1):
        raise RuntimeError("Graf niepełny")
    factors = tuple(calc.market_multiplier(t) for t in range(p.horizon_slots))
    distinct = sorted(set(factors))
    periods = tuple(distinct.index(x) for x in factors)
    profit = np.empty((len(distinct), n, n), dtype=np.int64)
    for k, m in enumerate(distinct):
        passengers = np.minimum(
            np.rint(demand * m).astype(np.int64), p.aircraft_capacity
        )
        price = np.rint(fare * (0.85 + 0.20 * m) * 100).astype(np.int64)
        profit[k] = passengers * price - costs
    if int(np.max(np.abs(profit))) * p.horizon_slots >= 2**58:
        raise OverflowError("Przekroczony zakres bezpieczny dla DP.")
    return Problem(
        "EPWA",
        airports,
        routes,
        Market(codes, profit, periods),
        CompleteOutgoing(outgoing),
        sum(activity.values()),
        p,
    ), travel


def verify(p, plan, score):
    """Sprawdza każdy wykorzystany odcinek wzorami z mastera, niezależnie od NumPy."""
    if errors := validate_schedule(plan, p):
        raise ValueError(errors)
    total = 0
    for f in plan.flights:
        r = p.routes[f.origin, f.destination]
        m = calc.market_multiplier(f.departure_slot)
        demand = round((95 + min(60, r.airport_activity)) * m)
        price = round((220 + 0.42 * round(r.distance_km, 2)) * (0.85 + 0.20 * m) * 100)
        profit = (
            min(demand, p.parameters.aircraft_capacity) * price - r.variable_cost_grosz
        )
        if profit != p.market[f.origin, f.destination].profit_grosz[f.departure_slot]:
            raise ValueError("Rozbieżny zysk lotu")
        total += profit
    if score != total:
        raise ValueError("Niezgodny zysk")


def solve_dense(p, travel):
    """Ta sama rekurencja co exact.solve_exact, macierz kierunków na jeden slot."""
    codes = tuple(p.airports)
    n = len(codes)
    h = p.parameters.horizon_slots
    ground = p.parameters.turnaround_slots
    hub = codes.index(p.hub)
    absent = -(2**60)
    values = np.full((h + int(travel.max()) + ground + 1, n), absent, dtype=np.int64)
    values[h : h + ground + 1, hub] = 0
    choices = np.full((h, n), -1, dtype=np.int32)
    offsets = (travel + ground) * n + np.arange(n, dtype=np.int32)
    rows = np.arange(n)
    profit = p.market.payoffs
    for t in range(h - 1, -1, -1):
        candidates = values[t:].reshape(-1)[offsets]
        candidates += profit[p.market.periods[t]]
        np.fill_diagonal(candidates, absent)
        best = candidates.argmax(axis=1)
        totals = candidates[rows, best]
        fly = (totals > values[t + 1]) & (totals > absent // 2)
        choices[t, fly] = best[fly]
        values[t] = np.where(fly, totals, values[t + 1])
    flights = []
    t = 0
    a = hub
    while t < h:
        b = int(choices[t, a])
        if b < 0:
            t += 1
        else:
            flights.append(Flight(codes[a], codes[b], t))
            t += int(travel[a, b]) + ground
            a = b
    result = ExactSolution(FlightSchedule(tuple(flights)), int(values[0, hub]))
    verify(p, result.schedule, result.operating_profit_grosz)
    return result


def direct_start(p):
    """profit_time dla pełnego grafu metrycznego. Najkrótszy powrót jest bezpośredni."""
    params = p.parameters
    h = params.horizon_slots
    turn = params.turnaround_slots
    a = p.hub
    ready = 0
    prefix = []
    score = high = 0
    best = FlightSchedule()
    while ready < h:
        # Dla jednakowego mnożnika i dodatniego zysku wcześniejszy termin dominuje.
        slots = {}
        for t in range(ready, min(h, ready + 33)):
            slots.setdefault(p.market.periods[t], t)
        rank = None
        for r in p.outgoing[a]:
            b = r.destination
            extra = 0 if b == p.hub else turn + p.routes[b, p.hub].duration_slots
            row = p.market[a, b].profit_grosz
            for t in slots.values():
                if t + r.duration_slots + extra > h:
                    break
                gain = row[t]
                if gain <= 0:
                    continue
                key = (gain / (t - ready + r.duration_slots + turn), gain, -t)
                if rank is None or key > rank:
                    rank = key
                    chosen = r, t, gain
        if rank is None:
            break
        route, t, gain = chosen
        prefix.append(Flight(a, route.destination, t))
        a = route.destination
        ready = t + route.duration_slots + turn
        score += gain
        closed = score + (p.market[a, p.hub].profit_grosz[ready] if a != p.hub else 0)
        if closed > high:
            high = closed
            last = () if a == p.hub else (Flight(a, p.hub, ready),)
            best = FlightSchedule(tuple(prefix) + last)
    verify(p, best, high)
    return best
