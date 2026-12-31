"""Wspólna siatka dla pięciu startów oraz niezależne sprawdzenie nastaw."""

import math
from dataclasses import dataclass, replace

from samoloty_najw_zysk.annealing import SAConfig
from samoloty_najw_zysk.neighborhoods import MODES

from .plain_design import AXES, COLD, LOSS_PLN, PROBABILITIES
from .sa_grid import EQUAL, FOUR, MAIN, SEEDS, SINGLES

STARTS = ("profit_time", "random", "profit_cost", "farthest", "empty")
CASES = ("200x7", "200x1", "1000x30")
TEST = range(910000, 910030)
SHARES = {
    0: (1, 0),
    10: (3, 2),
    25: (1, 2),
    50: (1, 6),
    75: (1, 18),
    90: (1, 54),
    100: (0, 1),
}
BASE = SAConfig(weights=MAIN)


@dataclass(frozen=True)
class Setting:
    cfg: SAConfig = BASE
    mode: str = "weighted"
    method: str = "SA"


def plan(start):
    """Etykiety osi wskazują unikalne uruchomienia. Jawne wagi i tryby są rozłączne."""
    keys = {}
    axes = {}

    def add(f, x, mode="weighted", **kw):
        if mode != "weighted":
            kw["weights"] = None
        obj = Setting(replace(BASE, **kw), mode)
        k = keys.setdefault(obj, f"{f}.{x}")
        axes[f, str(x)] = k

    add("ref", "base")
    for f, values in AXES.items():
        for v in values:
            add(f, "auto" if v is None else v, **{f: v})
    for p in PROBABILITIES:
        add("p0", p, initial_pln=-LOSS_PLN / math.log(p / 100))
    for k in AXES["cooling"]:
        add("hot", k, initial_pln=200000, cooling=k)
    for k, v in SINGLES.items():
        add("single", k, weights=v)
    for m in MODES:
        add("mode", m, mode=m)
    for pct, (a, b) in SHARES.items():
        w = (a,) * 6 + (b,)
        add("share", pct, weights=w)
        if pct in (25, 75, 90):
            for t in (500, 200000):
                add(f"share{t}", pct, weights=w, initial_pln=t)
    for k, w in (
        ("four", FOUR),
        ("equal", EQUAL),
        ("half", MAIN),
        ("full", SINGLES["window"]),
    ):
        add("mix", k, weights=w)
    if start == "empty":
        for x in (1, 5, 10, 25, 50, 90):
            add(
                "launch",
                x,
                weights=(0, x if x != 50 else 1, 0, 0, 0, 0, 100 - x if x != 50 else 1),
            )
    add("control", "cold", initial_pln=COLD, final_pln=COLD)
    return {k: o for o, k in keys.items()}, axes


def control(setting, method):
    if method == "LS10":
        return Setting(SAConfig(weights=setting.cfg.weights), setting.mode, method)
    if method == "cold":
        return Setting(
            replace(setting.cfg, initial_pln=COLD, final_pln=COLD), setting.mode
        )
    raise ValueError(method)


def modes():
    """Dodatkowe przekroje dla wbudowanych trybów smart i window."""
    jobs = {}
    links = {}
    for mode in ("smart", "window"):
        for field in (
            "initial_pln",
            "alpha",
            "final_pln",
            "steps",
            "per_level",
            "cooling",
        ):
            for value in AXES[field]:
                obj = Setting(SAConfig(**{field: value}), mode)
                v = "auto" if value is None else str(value)
                key = jobs.setdefault(obj, f"{mode}.{field}.{v}")
                links[f"{mode}.{field}", v] = key
    return {key: obj for obj, key in jobs.items()}, links


def experiment(start, choice=None, thermal=None):
    if choice is None:
        return plan(start)
    candidates, _ = plan(start)
    tuned = candidates[choice]
    temp = candidates[thermal]
    if tuned.cfg.steps != 1200 or temp.cfg.steps != 1200:
        raise ValueError("Nierówny budżet")
    if temp.cfg.weights != MAIN or "control.cold" in (choice, thermal):
        raise ValueError("Niewłaściwe nastawy do kontroli")
    keys = {}
    axes = {}
    for name, obj in [
        ("base", Setting()),
        ("tuned", tuned),
        ("thermal", temp),
        ("cold", control(tuned, "cold")),
        ("LS10", control(tuned, "LS10")),
        ("smart", Setting(SAConfig(), "smart")),
    ]:
        axes["check", name] = keys.setdefault(obj, name)
    return {k: v for v, k in keys.items()}, axes


def seeds(stage):
    return TEST if stage == "check" else SEEDS


def plan_seed(seed):
    return seed + 100000 if seed in SEEDS else seed + 200000
