"""Badanie wyżarzania bez window i retime. Cztery ruchy bez lokalnego DP."""

import math
from dataclasses import dataclass, replace

from samoloty_najw_zysk.annealing import SAConfig

from .sa_grid import CASES, FOUR, FULL, SINGLES

SIZES = CASES
DETAILED = ("200x1", *FULL)
PROFILES = range(30)
PANELS = ("validation", "sweep", "p0", "confirm", "holdout")
LOSS_PLN = 10000
PROBABILITIES = (1, 5, 10, 25, 50, 75, 90, 99)
COLD = 1e-5
DEFAULT = SAConfig(weights=FOUR)
WEIGHTS = {
    **{m: SINGLES[m] for m in ("shift", "loop", "detour", "remove", "replace")},
    "four": FOUR,
    "no_shift": (0, 1, 1, 1, 0, 0, 0),
    "no_loop": (1, 0, 1, 1, 0, 0, 0),
    "no_detour": (1, 1, 0, 1, 0, 0, 0),
    "no_remove": (1, 1, 1, 0, 0, 0, 0),
    "shift50": (3, 1, 1, 1, 0, 0, 0),
    "loop50": (1, 3, 1, 1, 0, 0, 0),
    "detour50": (1, 1, 3, 1, 0, 0, 0),
    "remove50": (1, 1, 1, 3, 0, 0, 0),
    "five": (1, 1, 1, 1, 0, 1, 0),
    "replace50": (1, 1, 1, 1, 0, 4, 0),
}
AXES = {
    "initial_pln": (100, 500, 2000, 10000, 50000, 200000, 1000000),
    "final_pln": (1, 10, 100, 1000, 5000, 10000),
    "per_level": (1, 5, 10, 30, 100, 300, 1200),
    "steps": (150, 300, 600, 1200, 2400, 4800),
    "alpha": (None, 0.5, 0.8, 0.9, 0.95, 0.98, 0.99, 1.0),
    "cooling": ("geometric", "linear", "reciprocal"),
}


@dataclass(frozen=True)
class Run:
    method: str
    mix: str
    config: SAConfig


def seeds(panel, profile):
    # Rozłączne zakresy dla planu i wyszukiwania. Dwa ziarna na plan w walidacji.
    if panel in ("validation", "confirm"):
        return 301000 + profile, (401000 + 2 * profile, 401001 + 2 * profile)
    if panel in ("sweep", "p0"):
        return 501000 + profile, (601000 + profile,)
    if panel == "holdout":
        return 701000 + profile, (801000 + profile,)
    raise ValueError(panel)


def design(panel):
    if panel not in PANELS:
        raise ValueError(panel)
    tasks = {}
    index = {}

    def add(method="SA", mix="four", **changes):
        if method == "cold":
            changes.update(initial_pln=COLD, final_pln=COLD)
        cfg = replace(DEFAULT, weights=WEIGHTS[mix], **changes)
        assert not cfg.weights[4] and not cfg.weights[6]
        key = Run(method, mix, cfg)
        if key not in tasks:
            tasks[key] = f"r{len(tasks):03d}"
        return tasks[key]

    if panel == "holdout":
        for method in ("SA", "cold", "LS10"):
            index["control", method] = add(method)
        index["selected", "linear"] = add(initial_pln=200000, cooling="linear")
        index["selected", "constant"] = add(alpha=1.0)
        index["selected", "geometric"] = add(initial_pln=1000000)
        return {v: k for k, v in tasks.items()}, index
    if panel == "confirm":
        for mix in ("shift", "replace"):
            for method in ("SA", "cold", "LS10", "LS1"):
                index["check_" + mix, method] = add(method, mix)
        return {v: k for k, v in tasks.items()}, index
    if panel == "p0":
        for percent in PROBABILITIES:
            t = -LOSS_PLN / math.log(percent / 100)
            index["p0", str(percent)] = add(initial_pln=t)
        return {v: k for k, v in tasks.items()}, index

    for method in ("SA", "cold", "LS10", "LS1"):
        index["control", method] = add(method)
    if panel == "validation":
        for t in (500, 10000, 50000):
            index["temperature", str(t)] = add(initial_pln=t)
    else:
        for field, values in AXES.items():
            for value in values:
                key = "auto" if value is None else str(value)
                index[field, key] = add(**{field: value})
        for curve in AXES["cooling"]:
            index["hot_curve", curve] = add(initial_pln=200000, cooling=curve)
        for mix in WEIGHTS:
            for method in ("SA", "cold", "LS10"):
                index["mix_" + method, mix] = add(method, mix)
        for n in AXES["steps"]:
            for method in ("LS10", "cold"):
                index["steps_" + method, str(n)] = add(method, steps=n)
    return {v: k for k, v in tasks.items()}, index
