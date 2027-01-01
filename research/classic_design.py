"""Badanie wyżarzania bez window i retime. Osobne porównania bez lokalnego DP."""

from dataclasses import replace
from statistics import mean

from .plain_design import COLD, DEFAULT, Run, design


def grid():
    tasks, axes = design("sweep")
    probs, index = design("p0")
    for pair, key in index.items():
        tasks["p" + key] = probs[key]
        axes[pair] = "p" + key
    return tasks, axes


def select_runs(rows):
    tasks, _ = grid()
    groups = {k: [] for k in tasks}
    for r in rows:
        groups[r["key"]].append(int(r["best"]))
    if any(len(g) != 30 for g in groups.values()):
        raise ValueError("Niepełny panel strojenia")

    def winner(thermal):
        return max(
            (
                k
                for k, t in tasks.items()
                if t.method == "SA"
                and t.config.steps == 1200
                and t.config.weights[5] == 0
                and (not thermal or t.mix == "four")
            ),
            key=lambda k: mean(groups[k]),
        )

    return winner(True), winner(False)


def validation(thermal, full):
    tasks, _ = grid()
    jobs = {}
    axes = {}

    def add(label, t):
        key = jobs.setdefault(t, label)
        axes["check", label] = key

    for name, t in (
        ("base", Run("SA", "four", DEFAULT)),
        ("thermal", tasks[thermal]),
        ("full", tasks[full]),
    ):
        add(name, t)
        for method in ("cold", "LS1", "LS10"):
            cfg = replace(DEFAULT, weights=t.config.weights)
            if method == "cold":
                cfg = replace(cfg, initial_pln=COLD, final_pln=COLD)
            add(name + "." + method, Run(method, t.mix, cfg))
    return {k: t for t, k in jobs.items()}, axes
