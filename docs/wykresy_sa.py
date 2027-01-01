"""Generuje lokalny panel z zapisanych danych bez połączenia z internetem."""

import csv
import json
from pathlib import Path

DOC = Path(__file__).resolve().parent
DATA = DOC.parent / "research" / "sa_grid"


def read(name):
    with (DATA / f"{name}.csv").open(encoding="utf-8-sig") as src:
        return list(csv.DictReader(src))


def build():
    source = (DOC / "panel_sa.template").read_text(encoding="utf-8")
    rows = read("summary")
    by_key = {(r["case"], r["label"]): r for r in rows}
    for r in rows:
        r["samples"] = []
    for r in read("raw"):
        by_key[r["case"], r["label"]]["samples"].append(float(r["gap"]))
    for r in read("context-summary"):
        by_key[r["case"], r["label"]]["context"] = r
    data = {"rows": rows, "groups": read("groups")}
    packed = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    (DOC / "Wykresy-SA.html").write_text(
        source.replace("GRIDJSON", packed), encoding="utf-8"
    )


if __name__ == "__main__":
    build()
