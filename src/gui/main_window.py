import json
import html
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QFormLayout, QPushButton, QLabel, QLineEdit, QComboBox, QTableWidget,
    QTableWidgetItem, QFileDialog, QMessageBox, QPlainTextEdit, QHeaderView,
    QStackedWidget)
try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    QWebEngineView = None

from .route_diagram import RouteDiagram
from sql.api_client import OpenSkyClient
from samoloty_najw_zysk.pipeline import prepare, optimize, export_schedule, DATA_ROOT, DEFAULT_CODES
from samoloty_najw_zysk.data_loader import latest_dataset,load_problem
from samoloty_najw_zysk.validation import summary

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
</script>
</body>
</html>
"""


class Worker(QThread):
    progress = pyqtSignal(str)
    result = pyqtSignal(object)
    error = pyqtSignal(str)
    def __init__(self, job):
        super().__init__(); self.job=job
    def run(self):
        try: self.result.emit(self.job(self.progress.emit))
        except Exception as e: self.error.emit(f"{type(e).__name__}: {e}")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('FlightOps BO2 — optymalizacja harmonogramu'); self.resize(1380,850)
        self.problem=None; self.schedule=None; self.worker=None; self.map_ready=False; self.map_payload=[]
        central=QWidget(); self.setCentralWidget(central); root=QHBoxLayout(central)
        left=QVBoxLayout(); root.addLayout(left,3)
        self.map_panel = QStackedWidget()
        self.route_diagram = RouteDiagram()
        self.map_panel.addWidget(self.route_diagram)
        left.addWidget(self.map_panel, 2)
        self.map = None
        if QWebEngineView is not None:
            self.map = QWebEngineView()
            self.map_panel.addWidget(self.map)
            self.map.loadFinished.connect(self.on_map_ready)
            self.map.setHtml(MAP_HTML)
        self.table=QTableWidget(0,6);self.table.setHorizontalHeaderLabels(['Wylot','Przylot','Slot startu','Slot końca','Pasażerowie','Zysk PLN']);self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch);left.addWidget(self.table,1)
        right=QVBoxLayout(); root.addLayout(right,2)
        form=QFormLayout();right.addLayout(form)
        self.hub=QLineEdit('EPWA');self.codes=QLineEdit(', '.join(DEFAULT_CODES));self.client_id=QLineEdit();self.secret=QLineEdit();self.secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.method=QComboBox()
        self.method.addItem('Heurystyka (4 starty, propagacja przesunięć)','heuristic')
        self.method.addItem('Konstrukcja zachłanna: zysk/czas','profit_time')
        self.method.addItem('DP – solver referencyjny (dokładny)','exact')
        for name,w in [('Baza ICAO',self.hub),('Lotniska (ICAO, przecinki)',self.codes),('OpenSky client ID',self.client_id),('OpenSky client secret',self.secret),('Metoda',self.method)]:form.addRow(name,w)
        note=QLabel('Historia: wczoraj 08:00–10:00 UTC. Jedno globalne zapytanie dla 2–30 lotnisk; cache współdzielony. Krótka próbka może pominąć połączenia; częstotliwość jest ekstrapolacją, nie pomiarem dobowym. Horyzont planowania: 30 dni. Dane logowania nie są zapisywane.');note.setWordWrap(True);right.addWidget(note)
        self.prepare_btn=QPushButton('Pobierz historię + wygeneruj model');self.load_btn=QPushButton('Wczytaj ostatni kompletny model');self.open_btn=QPushButton('Otwórz folder modelu');self.solve_btn=QPushButton('Optymalizuj');self.export_btn=QPushButton('Eksport harmonogramu CSV')
        for w in (self.prepare_btn,self.load_btn,self.open_btn,self.solve_btn,self.export_btn):right.addWidget(w)
        self.prepare_btn.clicked.connect(self.prepare_clicked);self.load_btn.clicked.connect(self.load_clicked);self.open_btn.clicked.connect(self.open_clicked);self.solve_btn.clicked.connect(self.solve_clicked);self.export_btn.clicked.connect(self.export_clicked)
        self.status=QLabel('Przygotuj dane lub wczytaj ostatni model.');self.status.setWordWrap(True);right.addWidget(self.status)
        self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.document().setMaximumBlockCount(400);right.addWidget(self.log,1)
        self.refresh_controls()
    def refresh_controls(self):
        busy=self.worker is not None
        self.prepare_btn.setEnabled(not busy);self.load_btn.setEnabled(not busy);self.open_btn.setEnabled(not busy);self.solve_btn.setEnabled(not busy and self.problem is not None);self.export_btn.setEnabled(not busy and self.schedule is not None)
    def start_job(self,job,done):
        if self.worker is not None:return
        self.worker=Worker(job);self.worker.progress.connect(self.log.appendPlainText);self.worker.result.connect(done);self.worker.error.connect(self.failed);self.worker.finished.connect(self.finished);self.refresh_controls();self.worker.start()
    def finished(self):
        w=self.worker;self.worker=None
        if w is not None:w.deleteLater()
        self.refresh_controls()
    def failed(self,msg):
        self.log.appendPlainText(msg);self.status.setText('Błąd operacji. Poprzedni kompletny model pozostaje dostępny.');QMessageBox.warning(self,'Błąd',msg)
    def prepare_clicked(self):
        hub=self.hub.text();codes=self.codes.text().replace(';',',').split(',');cid=self.client_id.text().strip();secret=self.secret.text();self.status.setText('Pobieranie historii i generowanie modelu…')
        def job(progress):return prepare(hub,codes,client=OpenSkyClient(cid,secret),progress=progress)
        self.start_job(job,self.prepared)
    def load_clicked(self):
        def job(progress):
            folder=latest_dataset(DATA_ROOT);return folder,load_problem(folder)
        self.start_job(job,self.prepared)
    def open_clicked(self):
        from pathlib import Path
        path=QFileDialog.getExistingDirectory(self,'Wybierz folder modelu (z parametry_ogolne.csv)')
        if path:self.start_job(lambda progress:(Path(path),load_problem(path)),self.prepared)
    def prepared(self,result):
        folder,self.problem=result;self.schedule=None;self.table.setRowCount(0);self.map_payload=[];self.render_map();self.status.setText(f'Model: {len(self.problem.airports)} lotnisk, {len(self.problem.routes)} skierowanych tras; baza {self.problem.hub}.');self.log.appendPlainText(str(folder))
        self.hub.setText(self.problem.hub)
        self.codes.setText(', '.join(self.problem.airports))
        try:
            metadata=json.loads((folder/'metadata.json').read_text(encoding='utf8'));self.log.appendPlainText(json.dumps(metadata,ensure_ascii=False))
            self.status.setText(self.status.text()+f" Źródło: {metadata.get('source','nieznane')}.")
        except (OSError,ValueError):self.log.appendPlainText('Brak metadanych źródła.')
        if not self.problem.routes:self.log.appendPlainText('Brak obserwowanych połączeń w wybranym zbiorze. Pusty harmonogram pozostaje dopuszczalny.')
    def solve_clicked(self):
        p=self.problem;method=self.method.currentData();self.start_job(lambda progress:optimize(p,method,progress=progress),self.solved)
    def solved(self,schedule):
        self.schedule=schedule;p=self.problem;info=summary(p,schedule);self.status.setText(f"Loty: {info['flights']} | operacyjny: {info['operating_profit_pln']:,.2f} PLN | netto: {info['net_profit_pln']:,.2f} PLN")
        self.table.setRowCount(len(schedule));self.map_payload=[]
        for i,f in enumerate(schedule.flights):
            r=p.routes[f.key];m=p.market[f.key];s=f.departure_slot;a=p.airports[f.origin];b=p.airports[f.destination]
            for j,v in enumerate([f.origin,f.destination,s,s+r.duration_slots,min(p.params.capacity,m.demand[s]),f'{m.profit_cents[s]/100:.2f}']):self.table.setItem(i,j,QTableWidgetItem(str(v)))
            self.map_payload.append(dict(callsign=f'Lot {i+1}, slot {s}',from_code=html.escape(a.code),to_code=html.escape(b.code),from_name=html.escape(a.name),to_name=html.escape(b.name),from_lat=a.latitude,from_lon=a.longitude,to_lat=b.latitude,to_lon=b.longitude,same_point=False))
        self.render_map()
    def on_map_ready(self, ok):
        if ok:
            self.map.page().runJavaScript('typeof renderFlights === "function" && typeof flightLayer !== "undefined"', self.show_map)
        else:
            self.show_map(False)

    def show_map(self, ready):
        self.map_ready = bool(ready)
        self.map_panel.setCurrentWidget(self.map if self.map_ready else self.route_diagram)
        self.render_map()

    def render_map(self):
        self.route_diagram.set_schedule(self.problem, self.schedule)
        if self.map_ready:self.map.page().runJavaScript('if(typeof renderFlights === "function") renderFlights('+json.dumps(self.map_payload)+');')
    def export_clicked(self):
        path,_=QFileDialog.getSaveFileName(self,'Zapis harmonogramu','harmonogram.csv','CSV (*.csv)')
        if path:
            try:export_schedule(self.problem,self.schedule,path);self.log.appendPlainText(f'Zapisano {path}')
            except Exception as e:self.failed(str(e))
    def closeEvent(self,event):
        if self.worker is not None:
            QMessageBox.information(self,'Operacja trwa','Poczekaj na zakończenie bieżącej operacji.');event.ignore()
        else:event.accept()
