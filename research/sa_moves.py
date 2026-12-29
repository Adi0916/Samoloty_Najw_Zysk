"""Odtwarza losowania na podstawie zapisanych śladów bez modyfikacji moves.py."""

import argparse
import random
from pathlib import Path

from samoloty_najw_zysk.annealing import acceptance_probability, initial_schedule
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.moves import sample_neighbor

from .sa_analysis import read
from .sa_study import problem_for, write_csv


class LoggedRandom(random.Random):
    """Przechwytuje wyłącznie wyniki publicznych wywołań RNG przez sample_neighbor."""

    def choice(self, seq):
        result = super().choice(seq)
        self.picks.append(result)
        return result

    def randint(self, a, b):
        size = len(self.picks)
        result = super().randint(a, b)
        if len(self.picks) == size:
            self.picks.append(result)
        return result

    def randrange(self, *args, **kwargs):
        result = super().randrange(*args, **kwargs)
        self.picks.append(result)
        return result


def segment(plan, index):
    if plan is None or index >= len(plan):
        return ""
    f = plan.flights[index]
    return f"{f.origin}-{f.destination}@{f.departure_slot}"


def replay(problem, trace, start, seed):
    rng = LoggedRandom(seed)
    current = initial_schedule(problem, start)
    score = schedule_profit_grosz(problem, current)
    best = max(0, score)
    if score != int(trace[0]["current_grosz"]):
        raise ValueError("Inny stan startowy.")
    rows = []
    for entry in trace[1:]:
        rng.picks = []
        candidate = sample_neighbor(problem, current, rng)
        op, idx, *extra = (*rng.picks, None) if len(rng.picks) == 1 else rng.picks
        changed = candidate is not None and candidate != current
        delta = None
        draw = None
        if changed:
            delta = schedule_profit_grosz(problem, candidate) - score
            if delta < 0:
                draw = rng.random()
                p = acceptance_probability(delta, float(entry["temperature_pln"]))
                decision = "accept_worse" if draw < p else "reject"
            else:
                decision = "improve" if delta > 0 else "tie"
        else:
            decision = "invalid" if candidate is None else "unchanged"
        accepted = decision in ("improve", "accept_worse", "tie")
        pos = idx if idx is not None else 0
        rows.append(
            {
                "step": entry["step"],
                "operator": op,
                "index": idx,
                "other_draws": " ".join(map(str, extra)),
                "before": segment(current, pos),
                "proposed": segment(candidate, pos),
                "size_before": len(current),
                "size_proposed": len(candidate) if candidate is not None else None,
                "decision": decision,
                "delta_grosz": delta,
                "record": int(accepted and score + delta > best),
            }
        )
        if accepted:
            current = candidate
            score += delta
            best = max(best, score)
        if (
            decision != entry["decision"]
            or score != int(entry["current_grosz"])
            or best != int(entry["best_grosz"])
            or str(delta if delta is not None else "") != entry["delta_grosz"]
            or str(draw if draw is not None else "") != entry["draw"]
        ):
            raise ValueError(f"Niezgodny krok {entry['step']}")
    return rows


def analyze(folder):
    problem = problem_for(5, 7)
    for variant in ("base", "initial_pln=200000"):
        raw = next(r for r in read(folder / "raw-5x7.csv") if r["variant"] == variant)
        rows = replay(
            problem,
            read(folder / f"trace-5x7-{variant}.csv"),
            raw["start"],
            int(raw["seed"]),
        )
        write_csv(folder / f"moves-5x7-{variant}.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/sa"))
    analyze(parser.parse_args().out)
