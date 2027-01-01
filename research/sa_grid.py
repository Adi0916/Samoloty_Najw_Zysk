"""Plan doświadczeń SA. Każdy punkt jest identyfikowany pełną konfiguracją."""

from dataclasses import dataclass, replace

from samoloty_najw_zysk.annealing import SAConfig
from samoloty_najw_zysk.weights import OPERATORS

CASES = tuple(f"{n}x{d}" for n in (100, 200, 500, 1000) for d in (1, 7, 30))
FULL = ("200x7", "1000x30")
SEEDS = range(60, 90)
MAIN = (1, 1, 1, 1, 1, 1, 6)
EQUAL = (1,) * 7
FOUR = (1, 1, 1, 1, 0, 0, 0)
REF = SAConfig(weights=MAIN)
SINGLES = {m: tuple(int(m == o) for o in OPERATORS) for m in OPERATORS}
BLENDS = {
    "four": FOUR,
    "equal": EQUAL,
    "half": MAIN,
    "three": (0, 0, 0, 0, 1, 1, 1),
    "loop+window": (0, 1, 0, 0, 0, 0, 1),
    "replace+window": (0, 0, 0, 0, 0, 1, 1),
    "retime+window": (0, 0, 0, 0, 1, 0, 1),
    "shift+window": (1, 0, 0, 0, 0, 0, 1),
    "detour+window": (0, 0, 1, 0, 0, 0, 1),
    "remove+window": (0, 0, 0, 1, 0, 0, 1),
    "old_window": (1, 1, 1, 1, 0, 0, 4),
}


@dataclass(frozen=True)
class Trial:
    label: str
    start: str
    config: SAConfig


def design(case):
    points = {}
    groups = []

    def add(group, label, start="profit_time", **change):
        cfg = replace(REF, **change)
        key = (start, cfg)
        if key not in points:
            points[key] = Trial(f"{group}.{label}", start, cfg)
        groups.append((group, str(label), points[key].label))

    for name, weights in SINGLES.items():
        add("only", name, weights=weights)
    for name in ("four", "equal", "half", "old_window"):
        add("blend", name, weights=BLENDS[name])
    for t in (500, 10000, 50000):
        add("initial", t, initial_pln=t)
    for b in (300, 1200, 2400):
        add("steps", b, steps=b)
    add("start", "profit_time")
    add("start", "random", start="random")
    if case in FULL:
        for name, weights in list(BLENDS.items())[3:-1]:
            add("blend", name, weights=weights)
        for t in (100, 2000, 200000, 1000000):
            add("initial", t, initial_pln=t)
        for t in (1, 10, 100, 1000, 5000, 10000):
            add("final", t, final_pln=t)
        for l in (1, 5, 10, 30, 100, 300, 1200):
            add("level", l, per_level=l)
        for a in (None, 0.5, 0.80, 0.90, 0.95, 0.98, 0.99, 1.0):
            add("alpha", "auto" if a is None else a, alpha=a)
        for curve in ("linear", "reciprocal", "geometric"):
            add("curve", curve, cooling=curve)
            add("hot_curve", curve, initial_pln=200000, cooling=curve)
        for b in (150, 600, 4800):
            add("steps", b, steps=b)
        for start in ("empty", "farthest", "profit_cost"):
            add("start", start, start=start)
        for i, name in enumerate(OPERATORS):
            w = tuple(0 if i == j else 1 for j in range(7))
            add("without", name, weights=w)
        add("without", "none", weights=EQUAL)
        for pct in (0, 10, 25, 50, 75, 90, 100):
            # Skrócone proporcje umożliwiają rozpoznanie istniejącego punktu.
            weights = {
                0: (1, 0),
                10: (3, 2),
                25: (1, 2),
                50: (1, 6),
                75: (1, 18),
                90: (1, 54),
                100: (0, 1),
            }
            other, win = weights[pct]
            add("share", pct, weights=(other,) * 6 + (win,))
        for start in ("random", "empty"):
            for name, weights in {**SINGLES, "four": FOUR, "half": MAIN}.items():
                add(start, name, start=start, weights=weights)
        for name, weights in {**SINGLES, "four": FOUR, "half": MAIN}.items():
            for t in ("cold", 10000, 200000):
                params = (
                    {"initial_pln": t}
                    if t != "cold"
                    else {"initial_pln": 1e-5, "final_pln": 1e-5}
                )
                add("temp_" + str(t), name, weights=weights, **params)
        # Z pustego planu tylko loop może wykonać pierwszy ruch.
        for pct in (0, 1, 5, 10, 25, 50, 90, 100):
            loop, win = (
                (0, 1) if pct == 0 else (1, 0) if pct == 100 else (pct, 100 - pct)
            )
            add("launch", pct, start="empty", weights=(0, loop, 0, 0, 0, 0, win))
    return list(points.values()), groups
