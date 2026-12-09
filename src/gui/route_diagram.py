from math import cos, radians

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget


class RouteDiagram(QWidget):
    """Geograficzny schemat odcinków, dostępny bez mapy internetowej."""

    def __init__(self):
        super().__init__()
        self.airports = {}
        self.legs = set()
        self.setMinimumHeight(190)

    def set_schedule(self, problem, schedule):
        flights = schedule.flights if schedule else ()
        codes = dict.fromkeys(code for flight in flights for code in flight.key)
        self.airports = {code: problem.airports[code] for code in codes}
        self.legs = {tuple(sorted(flight.key)) for flight in flights}
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#19232e"))
        painter.setPen(QColor("#eef4fa"))
        if not self.airports:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Trasy pojawią się po optymalizacji.")
            return

        painter.drawText(QPointF(16, 24), "Schemat tras")
        airports = self.airports.values()
        latitude_scale = cos(radians(sum(a.latitude for a in airports) / len(airports)))
        # Rozwiń długości wokół pierwszego lotniska, również przy przekroczeniu południka 180°.
        center = next(iter(airports)).longitude
        projected = {
            a.code: (((a.longitude - center + 180) % 360 - 180) * latitude_scale, -a.latitude)
            for a in airports
        }
        xs, ys = zip(*projected.values())
        width, height = max(xs) - min(xs), max(ys) - min(ys)
        scale = min(max(1, self.width() - 112) / max(width, .01),
                    max(1, self.height() - 105) / max(height, .01))
        origin_x, origin_y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        points = {
            code: QPointF(self.width() / 2 + (x - origin_x) * scale,
                          (self.height() + 18) / 2 + (y - origin_y) * scale)
            for code, (x, y) in projected.items()
        }

        painter.setPen(QPen(QColor("#56c3da"), 2))
        for origin, destination in self.legs:
            painter.drawLine(points[origin], points[destination])

        painter.setPen(QPen(QColor("#eef4fa"), 1.5))
        painter.setBrush(QColor("#2688a9"))
        for code, point in points.items():
            painter.drawEllipse(point, 5, 5)
            painter.drawText(point + QPointF(9, -6), code)
