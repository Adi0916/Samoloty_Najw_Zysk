"""Parametry i obliczenia SA dla lokalnej migawki z badań BO2."""

import sys
from dataclasses import dataclass, replace
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
)

from samoloty_najw_zysk.annealing import COOLING, SAConfig, anneal
from samoloty_najw_zysk.calculations import schedule_profit_grosz
from samoloty_najw_zysk.models import FlightSchedule
from samoloty_najw_zysk.weights import OPERATORS

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / "research/dense/airports.csv"


@dataclass(frozen=True)
class Request:
    n: int
    days: int
    hub: str
    start: str
    seed: int
    cfg: SAConfig


def solve(req):
    # Uruchamianie bezpośrednio przez src/samoloty_najw_zysk/__init__.py.
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from research.dense_model import dense_problem, direct_start, verify
    from research.random_profile import random_profile
    from research.sa_factorial import greedy_dense
    from research.synthesis_design import plan_seed

    p, _ = dense_problem(req.n, req.days)
    if req.hub not in p.airports:
        raise ValueError("Baza poza wybraną siecią.")
    p = replace(p, hub=req.hub)
    if req.start == "profit_time":
        s = direct_start(p)
    elif req.start == "random":
        s = random_profile(p, plan_seed(req.seed))
    elif req.start == "empty":
        s = FlightSchedule()
    else:
        s = greedy_dense(p, req.start)
    initial = schedule_profit_grosz(p, s)
    result = anneal(p, s, req.cfg, req.seed)
    verify(p, result.schedule, result.operating_profit_grosz)
    legs = [
        (
            f.origin,
            f.destination,
            f.departure_slot,
            f.departure_slot + p.routes[f.origin, f.destination].duration_slots,
        )
        for f in result.schedule.flights
    ]
    return initial, result, legs


def solve_exact_reference(req):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from research.dense_model import dense_problem, solve_dense, verify

    p, travel = dense_problem(req.n, req.days)
    if req.hub not in p.airports:
        raise ValueError("Baza poza wybraną siecią.")
    p = replace(p, hub=req.hub)
    result = solve_dense(p, travel)
    verify(p, result.schedule, result.operating_profit_grosz)
    legs = [
        (
            flight.origin,
            flight.destination,
            flight.departure_slot,
            flight.departure_slot
            + p.routes[flight.origin, flight.destination].duration_slots,
        )
        for flight in result.schedule.flights
    ]
    return result, legs


class Worker(QThread):
    ready = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, parent, req):
        super().__init__(parent)
        self.req = req

    def run(self):
        try:
            self.ready.emit(solve(self.req))
        except Exception as exc:  # noqa: BLE001 - błędy wątku przekazujemy do okna
            self.failed.emit(str(exc))


class ExactWorker(QThread):
    ready = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, parent, req):
        super().__init__(parent)
        self.req = req

    def run(self):
        try:
            self.ready.emit(solve_exact_reference(self.req))
        except Exception as exc:  # noqa: BLE001 - błędy wątku przekazujemy do okna
            self.failed.emit(str(exc))


class ParametersDialog(QDialog):
    def __init__(self, parent, airports):
        super().__init__(parent)
        self.setWindowTitle("Symulowane wyżarzanie • parametry")
        self.setMinimumWidth(495)
        self.airports = airports
        form = QFormLayout(self)

        def combo(name, values):
            box = QComboBox()
            box.addItems(values)
            form.addRow(name, box)
            return box

        def number(name, v, low=1, high=1000000):
            box = QSpinBox()
            box.setRange(low, high)
            box.setValue(v)
            form.addRow(name, box)
            return box

        form.addRow(
            QLabel("Lokalna sieć z badań BO2   •   Start i powrót w tej samej bazie")
        )
        self.network = combo("Lotniska × dni", ["200 × 7", "200 × 1", "1000 × 30"])
        self.hub = combo("Lotnisko bazowe", [])
        self.hub.setMaxVisibleItems(12)
        self.hub.setMinimumContentsLength(27)
        self.hub.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.network.currentIndexChanged.connect(self.update_hubs)
        self.update_hubs()
        self.start = combo(
            "Plan początkowy",
            ["profit_time", "random", "profit_cost", "farthest", "empty"],
        )
        self.seed = number("Ziarno", 60, 0, 2147483647)
        self.steps = number("Liczba prób", 1200)
        self.t0 = number("Temperatura T₀ (zł)", 10000, 1, 100000000)
        self.tk = number("Temperatura końcowa (zł)", 100)
        self.level = number("Próby na poziom", 10)
        self.cool = combo("Chłodzenie", ["Geometryczne", "Liniowe", "Odwrotne"])
        self.alpha = QLineEdit()
        self.alpha.setPlaceholderText("Automatycznie")
        self.cool.currentIndexChanged.connect(lambda i: self.alpha.setEnabled(i == 0))
        form.addRow("Mnożnik α", self.alpha)
        self.weights = QLineEdit("1 1 1 1 0 0 0")
        form.addRow("Wagi siedmiu ruchów", self.weights)
        form.addRow(QLabel("Kolejność wag  •  " + ", ".join(OPERATORS)))
        form.addRow(
            QLabel("Zero wyłącza ruch. Domyślnie działają cztery ruchy klasyczne.")
        )
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Oblicz trasę SA")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Anuluj")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def update_hubs(self):
        self.n, self.days = map(int, self.network.currentText().split(" × "))
        hub = self.hub.currentData()
        self.hub.clear()
        for code in list(self.airports)[: self.n]:
            self.hub.addItem(code + "  ·  " + self.airports[code]["airport_name"], code)
        self.hub.setCurrentIndex(max(0, self.hub.findData(hub)))

    def accept(self):
        try:
            alpha = (
                self.alpha.text().strip().replace(",", ".")
                if self.alpha.isEnabled()
                else ""
            )
            cfg = SAConfig(
                steps=self.steps.value(),
                initial_pln=self.t0.value(),
                final_pln=self.tk.value(),
                per_level=self.level.value(),
                cooling=COOLING[self.cool.currentIndex()],
                alpha=float(alpha) if alpha else None,
                weights=tuple(
                    map(float, self.weights.text().replace(",", ".").split())
                ),
            )
            self.req = Request(
                self.n,
                self.days,
                self.hub.currentData(),
                self.start.currentText(),
                self.seed.value(),
                cfg,
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Nieprawidłowe parametry", str(exc))
            return
        super().accept()
