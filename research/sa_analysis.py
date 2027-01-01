"""Porównanie po wspólnych numerach ziaren. Bez dodatkowych bibliotek."""

import argparse
import csv
import json
import random
from pathlib import Path
from statistics import mean

from .sa_study import write_csv


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def compare(data, case, variant, other):
    def series(label):
        return {
            int(r["seed"]): int(r["profit_grosz"])
            for r in data
            if r["variant"] == label and r["case"] == case
        }

    a, b = series(variant), series(other)
    if a.keys() != b.keys() or not a:
        raise ValueError(f"Niezgodne ziarna {case} {variant} {other}")
    diff = [a[s] - b[s] for s in sorted(a)]
    rng = random.Random(42)
    boot = sorted(
        sum(rng.choices(diff, k=len(diff))) / (100 * len(diff)) for _ in range(10_000)
    )
    return {
        "case": case,
        "A": variant,
        "B": other,
        "wins": sum(x > 0 for x in diff),
        "ties": diff.count(0),
        "losses": sum(x < 0 for x in diff),
        "mean_diff_pln": round(mean(diff) / 100, 2),
        "lo_pln": round(boot[249], 2),
        "hi_pln": round(boot[9749], 2),
    }


def analyze(folder):
    meta = json.loads((folder / "study.json").read_text(encoding="utf-8"))
    control = read(folder / "control.csv")
    pairs = []
    for info in meta["cases"]:
        key = f"{info['n']}x{info['days']}"
        data = read(folder / f"raw-{key}.csv") + control
        label = meta["selected"] if key == "5x7" else "selected"
        if not any(r["case"] == key and r["variant"] == label for r in data):
            label = {
                "cooling=linear": "linear",
                "cooling=reciprocal": "reciprocal",
            }.get(meta["selected"], "base")
        for other in ("base", "LS", "control"):
            pairs.append(compare(data, key, label, other))
        pairs.append(compare(data, key, "base", "control"))
    write_csv(folder / "pairs.csv", pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/sa"))
    analyze(parser.parse_args().out)
