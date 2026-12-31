"""Pierwszy zweryfikowany bieg, w którym SA poprawiło stały start profit_time."""

from pathlib import Path

from samoloty_najw_zysk.annealing import anneal

from .classic_design import validation
from .dense_model import dense_problem, direct_start
from .sa_analysis import read
from .sa_study import write_csv


def run():
    folder = Path(__file__).parent / "classic/200x1"
    choice = next(
        r for r in read(folder / "choices.csv") if r["start"] == "profit_time"
    )
    tasks, axes = validation(choice["thermal"], choice["full"])
    trials = {
        (int(r["seed"]), r["key"]): r
        for r in read(folder / "raw.csv")
        if r["stage"] == "check" and r["start"] == "profit_time"
    }
    z = min(
        z
        for (z, k), r in trials.items()
        if k == axes["check", "thermal"] and int(r["best"]) > int(r["initial"])
    )
    p, _ = dense_problem(200, 1)
    start = direct_start(p)

    def trace(name):
        k = axes["check", name]
        result = anneal(p, start, tasks[k].config, z, record=True)
        assert result.operating_profit_grosz == int(trials[z, k]["best"])
        return result.trace

    hot = trace("thermal")
    cold = trace("thermal.cold")
    rows = [
        {
            "seed": z,
            "step": a.step,
            "operator": a.operator,
            "decision": a.decision,
            "current": a.current_grosz,
            "best": a.best_grosz,
            "cold": b.best_grosz,
            "delta": a.delta_grosz,
            "probability": a.probability,
            "draw": a.draw,
        }
        for a, b in zip(hot, cold, strict=True)
    ]
    write_csv(folder / "trace.csv", rows)


if __name__ == "__main__":
    run()
