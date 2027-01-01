"""Samodzielny panel HTML dla trzech instancji."""

import csv
import json
from pathlib import Path

DOC = Path(__file__).parent
DATA = DOC.parent / "research" / "networks"


def read(case, name):
    with (DATA / case / f"{name}.csv").open(encoding="utf-8-sig") as src:
        return list(csv.DictReader(src))


def pack():
    output = {}
    for case in ("200x1", "200x7", "1000x30"):
        series = {}
        for stage in ("fit", "modes", "check"):
            for row in read(case, stage + "-summary"):
                series[stage, row["start"], row["key"]] = row
            for r in read(case, stage + "-axes"):
                s = r["start"]
                row = series[r["source_stage"], s, r["key"]]
                if int(row["n"]) != 30:
                    raise ValueError("Brak obserwacji")
                metrics = [
                    round(float(row[k]), 5)
                    for k in ("gap", "sd", "cpu_ms", "wall_ms", "profit_pln")
                ]
                metrics.append(
                    round(float(row["accepted"]), 5) if row["accepted"] else None
                )
                output.setdefault(s, {}).setdefault(r["factor"], {}).setdefault(
                    case, []
                ).append([r["value"], *metrics])
    return output


def build():
    source = (DOC / "network_panel.template").read_text(encoding="utf-8")
    bundle = json.dumps(pack(), ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    (DOC / "Sieci-SA.html").write_text(
        source.replace("PANEL_DATA", bundle), encoding="utf-8"
    )


if __name__ == "__main__":
    build()
