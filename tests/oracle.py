"""Wyrocznia do testów: niezależny solver brute force i generator małych instancji.

Brute force NIE korzysta z tablicy DP ani z memoizacji. Rekurencyjnie wylicza
wszystkie harmonogramy: każdy lot to (trasa, slot wylotu >= gotowość samolotu),
lądowanie musi mieścić się w horyzoncie, a rozwiązaniem jest dowolny ciąg lotów
kończący się w bazie (w tym pusty). Z modelu korzysta tylko dla zysku pojedynczego
lotu (`market.profit_grosz`), który jest osobno zweryfikowany w
test_unit_calculations.py.

Złożoność jest wykładnicza, więc używać tylko dla małych instancji
(N <= 4, horyzont ~ 20-30 slotów, loty >= 4 sloty).
"""
import random

from samoloty_najw_zysk.calculations import great_circle_distance_coordinates_km
from samoloty_najw_zysk.models import Flight, FlightSchedule, Problem

AIRPORT_TYPES = ("large_airport", "medium_airport")


def brute_force_optimum(problem: Problem) -> tuple[int, FlightSchedule]:
    hub = problem.hub
    horizon = problem.parameters.horizon_slots
    turnaround = problem.parameters.turnaround_slots

    best_profit = 0
    best_flights: tuple[Flight, ...] = ()

    def explore(airport: str, ready_slot: int, profit: int, flights: list[Flight]):
        nonlocal best_profit, best_flights
        if airport == hub and profit > best_profit:
            best_profit = profit
            best_flights = tuple(flights)

        for route in problem.outgoing[airport]:
            profits = problem.market[(route.origin, route.destination)].profit_grosz
            last_departure = horizon - route.duration_slots
            for slot in range(ready_slot, last_departure + 1):
                flights.append(Flight(route.origin, route.destination, slot))
                explore(
                    route.destination,
                    slot + route.duration_slots + turnaround,
                    profit + profits[slot],
                    flights,
                )
                flights.pop()

    explore(hub, 0, 0, [])
    return best_profit, FlightSchedule(best_flights)


def random_airports(n: int, seed: int, min_separation_km: float = 600.0) -> list[tuple]:
    """n lotnisk w prostokącie nad Europą, parami oddalonych o >= min_separation_km.

    Separacja 600 km gwarantuje loty >= 4 sloty (600 / 680 / 0.25 = 3.53 -> 4),
    więc głębokość rekurencji brute force pozostaje mała.
    Pierwsze lotnisko (T000) jest bazą.
    """
    rng = random.Random(seed)
    rows: list[tuple] = []
    for _ in range(10_000):
        if len(rows) == n:
            return rows
        latitude = round(rng.uniform(40, 55), 4)
        longitude = round(rng.uniform(0, 30), 4)
        if all(
            great_circle_distance_coordinates_km(latitude, longitude, row[3], row[4])
            >= min_separation_km
            for row in rows
        ):
            index = len(rows)
            rows.append(
                (f"T{index:03d}", f"Test {index}", rng.choice(AIRPORT_TYPES), latitude, longitude)
            )
    raise RuntimeError("Nie udało się rozmieścić lotnisk z zadaną separacją.")


def random_states(rows: list[tuple], seed: int) -> list[list]:
    """Zamrożone stany samolotów: losowa liczba maszyn stojących dokładnie na lotnisku.

    Dzięki temu aktywność (a więc popyt) różni się między lotniskami, w tym
    przekracza próg 60 ograniczający bonus popytu.
    """
    rng = random.Random(seed)
    states = []
    for row in rows:
        for number in range(rng.choice((0, 5, 30, 80))):
            # [icao24, callsign, kraj, time_pos, last_contact, lon, lat, baro_alt, on_ground]
            states.append([f"{row[0]}{number}", "X", "Poland", 1, 1, row[4], row[3], 0, True])
    return states
