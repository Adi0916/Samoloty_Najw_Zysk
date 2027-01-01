import csv
import json
from pathlib import Path
from PyQt6.QtGui import QAction
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from dane.sciezka import SCIEZKA
from gui.sa_dialog import (
    SNAPSHOT,
    ExactWorker,
    ParametersDialog,
    Request,
    Worker,
)
from samoloty_najw_zysk.annealing import SAConfig


def find_airports_csv() -> Path:
    relative_target = Path("dane") / "lotniska.csv"
    here = Path(__file__).resolve()
    for parent in [here.parent, *here.parents]:
        candidate = parent / relative_target
        if candidate.exists():
            return candidate
        samoloty_candidate = parent / "Samoloty_Najw_Zysk" / relative_target
        if samoloty_candidate.exists():
            return samoloty_candidate
    return Path.cwd() / relative_target


AIRPORTS_CSV_PATH = find_airports_csv()


def load_airports_from_csv(csv_path: Path = AIRPORTS_CSV_PATH) -> dict[str, dict]:
    if not csv_path.exists():
        return {}

    airports_by_code = {}
    with open(csv_path, mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            icao = (row.get("icao_code") or "").strip().upper()
            lat_raw = row.get("latitude")
            lon_raw = row.get("longitude")
            if not icao or not lat_raw or not lon_raw:
                continue
            try:
                lat = float(lat_raw)
                lon = float(lon_raw)
            except ValueError:
                continue

            airports_by_code[icao] = {
                "icao_code": icao,
                "airport_name": (row.get("airport_name") or icao).strip(),
                "latitude": lat,
                "longitude": lon,
            }
    return airports_by_code


def build_path_segments(path_codes: list[str], airports_by_code: dict[str, dict]) -> list[dict]:
    segments = []
    for idx in range(len(path_codes) - 1):
        from_code = (path_codes[idx] or "").strip().upper()
        to_code = (path_codes[idx + 1] or "").strip().upper()
        dep = airports_by_code.get(from_code)
        arr = airports_by_code.get(to_code)
        if not dep or not arr:
            continue

        segments.append({
            "step": idx + 1,
            "callsign": f"Step {idx + 1}",
            "from_code": from_code,
            "to_code": to_code,
            "from_name": dep["airport_name"],
            "to_name": arr["airport_name"],
            "from_lat": dep["latitude"],
            "from_lon": dep["longitude"],
            "to_lat": arr["latitude"],
            "to_lon": arr["longitude"],
            "same_point": from_code == to_code,
        })
    return segments


MAP_HTML = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<title>Flights Map</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html, body, #map { height: 100%; margin: 0; padding: 0; background: #1e2229; }
  .pin-wrapper {
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .pin-dot {
    width: 14px;
    height: 14px;
    border-radius: 50%;
    border: 2.5px solid #ffffff;
    box-shadow: 0 0 5px rgba(0, 0, 0, 0.75);
  }
  .arrow-icon {
    font-size: 18px;
    font-weight: bold;
    text-shadow: 0 0 3px #ffffff, 0 0 6px #ffffff;
  }
</style>
</head>
<body>
<div id="map"></div>
<script>
  const map = L.map('map', { worldCopyJump: true }).setView([25, 10], 2);

  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 18,
    attribution: '© OpenStreetMap'
  }).addTo(map);

  const flightLayer = L.layerGroup().addTo(map);
  const flightLines = [];
  let selectedFlightIndex = -1;

  const ROUTE_COLORS = [
    '#1e88e5', '#2e7d32', '#e53935', '#8e24aa',
    '#fb8c00', '#00897b', '#3949ab', '#c0ca33',
    '#d81b60', '#6d4c41', '#039be5', '#43a047'
  ];

  function pickColor(index, prevColor) {
    let color = ROUTE_COLORS[(index * 5) % ROUTE_COLORS.length];
    if (color === prevColor) {
      color = ROUTE_COLORS[(index * 5 + 1) % ROUTE_COLORS.length];
    }
    return color;
  }

  function createPinIcon(color) {
    return L.divIcon({
      className: 'pin-wrapper',
      html: `<div class="pin-dot" style="background-color: ${color};"></div>`,
      iconSize: [18, 18],
      iconAnchor: [9, 9]
    });
  }

  function screenAngleDeg(lat1, lon1, lat2, lon2) {
    const pt1 = map.latLngToLayerPoint([lat1, lon1]);
    const pt2 = map.latLngToLayerPoint([lat2, lon2]);
    const dx = pt2.x - pt1.x;
    const dy = pt2.y - pt1.y;
    return Math.atan2(dy, dx) * (180 / Math.PI);
  }

  function renderFlights(flights) {
    flightLayer.clearLayers();
    flightLines.length = 0;
    selectedFlightIndex = -1;
    let prevColor = null;
    const bounds = [];

    flights.forEach((f, idx) => {
      const fromLat = Number(f.from_lat);
      const fromLon = Number(f.from_lon);
      const toLat = Number(f.to_lat);
      const toLon = Number(f.to_lon);

      if ([fromLat, fromLon, toLat, toLon].some(Number.isNaN)) {
        return;
      }

      const color = pickColor(idx, prevColor);
      prevColor = color;

      const p1 = [fromLat, fromLon];
      const p2 = [toLat, toLon];
      bounds.push(p1, p2);

      const popupHtml = `<b>${f.callsign || 'Step'}</b><br>${f.from_code} → ${f.to_code}`;

      const dashedLine = L.polyline([p1, p2], {
        color: color,
        weight: 2.5,
        opacity: 0.9,
        dashArray: '8, 8'
      }).addTo(flightLayer);
      flightLines.push(dashedLine);
      dashedLine.bindPopup(popupHtml);

      const pinIcon = createPinIcon(color);
      L.marker(p1, { icon: pinIcon })
        .bindPopup(`<b>${f.from_code} (${f.from_name || ''})</b><br>lat: ${fromLat}, lon: ${fromLon}`)
        .addTo(flightLayer);

      L.marker(p2, { icon: pinIcon })
        .bindPopup(`<b>${f.to_code} (${f.to_name || ''})</b><br>lat: ${toLat}, lon: ${toLon}`)
        .addTo(flightLayer);

      if (!f.same_point) {
        const midLat = (fromLat + toLat) / 2;
        const midLon = (fromLon + toLon) / 2;
        const angle = screenAngleDeg(fromLat, fromLon, toLat, toLon);

        const arrowIcon = L.divIcon({
          className: '',
          html: `<div class="arrow-icon" style="color: ${color}; transform: rotate(${angle}deg); line-height: 20px; text-align: center;">➤</div>`,
          iconSize: [20, 20],
          iconAnchor: [10, 10]
        });

        L.marker([midLat, midLon], { icon: arrowIcon, interactive: false }).addTo(flightLayer);
      }
    });

    if (bounds.length > 0) {
      map.fitBounds(bounds, { padding: [35, 35] });
    }
  }

  function resetMap() {
    renderFlights([]);
    map.setView([25, 10], 2);
  }

  function highlightFlight(index) {
    selectedFlightIndex = Number(index);
    flightLines.forEach((line, idx) => {
      if (idx === selectedFlightIndex) {
        line.setStyle({
          weight: 8,
          opacity: 1,
          dashArray: null
        });
        line.bringToFront();
      } else {
        line.setStyle({
          weight: 2.5,
          opacity: 0.9,
          dashArray: '8, 8'
        });
      }
    });
  }
</script>
</body>
</html>
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Flight Analytics - Path Map")
        self.resize(1280, 760)
        self.airports_by_code = load_airports_from_csv()
        self.worker = self.dialog = self.sa_segments = self.req = None
        self.sa_profit_grosz = self.dp_profit_grosz = None

        self._setup_ui()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.web_view = QWebEngineView()
        self.web_view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.web_view.setHtml(MAP_HTML)
        self.web_view.loadFinished.connect(lambda ok: self.draw_path_from_csv() if ok else None)
        root_layout.addWidget(self.web_view, stretch=1)

        right_panel = QFrame()
        right_panel.setFixedWidth(220)
        right_panel.setStyleSheet("background-color: #2b2f36; color: #f0f0f0;")
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(12, 12, 12, 12)
        right_layout.setSpacing(10)

        self.sa_button = QPushButton("Wyżarzanie SA…")
        self.sa_button.setMinimumHeight(38)
        self.sa_button.clicked.connect(self.configure_sa)
        right_layout.addWidget(self.sa_button)
        self.dp_button = QPushButton("Dokładne DP")
        self.dp_button.setMinimumHeight(38)
        self.dp_button.setToolTip(
            "Oblicz dokładne optimum dla porównania z wynikiem SA."
        )
        self.dp_button.clicked.connect(self.start_exact)
        right_layout.addWidget(self.dp_button)
        self.clear_button = QPushButton("Wyczyść")
        self.clear_button.setMinimumHeight(38)
        self.clear_button.setToolTip(
            "Usuń wyniki i wybraną konfigurację, aby rozpocząć nowy bieg SA."
        )
        self.clear_button.clicked.connect(self.clear_results)
        right_layout.addWidget(self.clear_button)
        self.info = QLabel("Wybierz bazę i parametry, aby obliczyć trasę.")
        self.info.setWordWrap(True)
        right_layout.addWidget(self.info)
        self.legs = QListWidget()
        self.legs.setStyleSheet("border: 0; font-size: 12px;")
        self.legs.itemClicked.connect(self.highlight_leg)
        right_layout.addWidget(self.legs, stretch=1)
        root_layout.addWidget(right_panel)

    def highlight_leg(self, item):
        index = self.legs.row(item)
        self.web_view.page().runJavaScript(f"highlightFlight({index});")

    def draw_path_from_csv(self):
        segments = self.sa_segments
        if segments is None:
            segments = build_path_segments(SCIEZKA, self.airports_by_code)
        payload = json.dumps(segments, ensure_ascii=False)
        self.web_view.page().runJavaScript(f"renderFlights({payload});")

    def configure_sa(self):
        if self.dialog is None:
            airports = load_airports_from_csv(SNAPSHOT)
            if not airports:
                QMessageBox.warning(self, "Brak sieci", str(SNAPSHOT))
                return
            self.dialog = ParametersDialog(self, airports)
        if self.dialog.exec():
            self.start_sa(self.dialog.req)

    def start_sa(self, req):
        self.req = req
        self.sa_profit_grosz = None
        self.dp_profit_grosz = None
        self.sa_button.setEnabled(False)
        self.dp_button.setEnabled(False)
        self.clear_button.setEnabled(False)
        self.legs.clear()
        self.sa_segments = []
        self.draw_path_from_csv()
        self.info.setText(f"Obliczam trasę z {req.hub}…")
        self.worker = Worker(self, req)
        self.worker.ready.connect(self.show_sa)
        self.worker.failed.connect(lambda msg: self.info.setText("Błąd SA. " + msg))
        self.worker.finished.connect(self.finish_worker)
        self.worker.start()

    def start_exact(self):
        req = self.req or Request(200, 7, "EPWA", "profit_time", 60, SAConfig())
        self.dp_profit_grosz = None
        self.sa_button.setEnabled(False)
        self.dp_button.setEnabled(False)
        self.clear_button.setEnabled(False)
        self.legs.clear()
        self.sa_segments = []
        self.draw_path_from_csv()
        self.info.setText(f"Obliczam dokładne optimum DP dla {req.hub}…")
        self.worker = ExactWorker(self, req)
        self.worker.ready.connect(self.show_exact)
        self.worker.failed.connect(lambda msg: self.info.setText("Błąd DP. " + msg))
        self.worker.finished.connect(self.finish_worker)
        self.worker.start()

    def finish_worker(self):
        self.worker.deleteLater()
        self.worker = None
        self.sa_button.setEnabled(True)
        self.dp_button.setEnabled(True)
        self.clear_button.setEnabled(True)

    def clear_results(self):
        if self.worker is not None:
            return
        self.dialog = None
        self.req = None
        self.sa_profit_grosz = None
        self.dp_profit_grosz = None
        self.sa_segments = []
        self.legs.clear()
        self.info.setText("Wyczyszczono. Możesz wprowadzić nowe parametry SA.")
        self.web_view.page().runJavaScript("resetMap();")

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
            self.info.setText("Poczekaj na zakończenie obliczeń przed zamknięciem.")
        else:
            super().closeEvent(event)

    def show_sa(self, data):
        initial, result, legs = data
        req = self.worker.req
        self.sa_profit_grosz = result.operating_profit_grosz
        codes = [req.hub] + [b for _, b, _, _ in legs]
        self.sa_segments = build_path_segments(codes, load_airports_from_csv(SNAPSHOT))
        self.draw_path_from_csv()

        def money(x):
            return f"{x / 100:,.2f} zł".replace(",", " ").replace(".", ",")

        def stamp(t):
            return f"D{1 + t // 96} {t // 4 % 24:02}:{t % 4 * 15:02}"

        self.info.setText(
            f"{req.hub}  ·  {req.n} lotnisk  ·  {req.days} dni\n"
            f"{req.start}  ·  {req.cfg.steps} prób\n\n"
            f"Zysk operacyjny SA\n{money(result.operating_profit_grosz)}\n\n"
            f"Zysk na starcie\n{money(initial)}\n\n"
            f"Przyjęte straty   {result.accepted_worse}\n"
            f"Liczba lotów   {len(legs)}"
            + self._dp_comparison(money)
        )
        for i, (a, b, depart, land) in enumerate(legs, 1):
            self.legs.addItem(f"{i}.  {a} → {b}\n{stamp(depart)} – {stamp(land)}\n")

    def show_exact(self, data):
        result, legs = data
        req = self.worker.req
        self.dp_profit_grosz = result.operating_profit_grosz
        codes = [req.hub] + [b for _, b, _, _ in legs]
        self.sa_segments = build_path_segments(codes, load_airports_from_csv(SNAPSHOT))
        self.draw_path_from_csv()

        def money(x):
            return f"{x / 100:,.2f} zł".replace(",", " ").replace(".", ",")

        def stamp(t):
            return f"D{1 + t // 96} {t // 4 % 24:02}:{t % 4 * 15:02}"

        self.info.setText(
            f"{req.hub}  ·  {req.n} lotnisk  ·  {req.days} dni\n\n"
            f"Dokładne optimum DP\n{money(result.operating_profit_grosz)}\n\n"
            f"Liczba lotów   {len(legs)}"
            + self._dp_comparison(money)
        )
        for i, (a, b, depart, land) in enumerate(legs, 1):
            self.legs.addItem(f"{i}.  {a} → {b}\n{stamp(depart)} – {stamp(land)}\n")

    def _dp_comparison(self, money):
        if self.sa_profit_grosz is None or self.dp_profit_grosz is None:
            return ""
        gap = self.dp_profit_grosz - self.sa_profit_grosz
        percentage = (
            100 * gap / self.dp_profit_grosz if self.dp_profit_grosz else 0
        )
        return (
            f"\n\nLuka SA do optimum DP\n{money(gap)} "
            f"({percentage:.2f}%)"
        )
