"""Spójny start na pełnym grafie. Losowanie nie korzysta z cen ani z zysków."""

import random

from samoloty_najw_zysk.models import Flight, FlightSchedule, Problem
from samoloty_najw_zysk.validation import validate_schedule


def random_profile(p: Problem, seed: int) -> FlightSchedule:
    rng = random.Random(seed)
    ready = 0
    port = p.hub
    flights = []
    horizon = p.parameters.horizon_slots
    turn = p.parameters.turnaround_slots
    while ready < horizon:
        options = []
        for route in p.outgoing[port]:
            dest = route.destination
            reserve = 0
            if dest != p.hub:
                back = p.routes.get((dest, p.hub))
                if back is None:
                    continue
                reserve = turn + back.duration_slots
            slack = horizon - ready - route.duration_slots - reserve
            if slack >= 0:
                options.append((route, slack))
        if not options:
            break
        route, slack = rng.choice(options)
        departure = ready + rng.randint(0, min(32, slack))
        port = route.destination
        flights.append(Flight(route.origin, port, departure))
        ready = departure + route.duration_slots + turn
    plan = FlightSchedule(tuple(flights))
    if errors := validate_schedule(plan, p):
        raise ValueError(errors)
    return plan
