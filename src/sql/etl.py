"""Jedno globalne okno 2 h, niezależne od listy lotnisk; cache SQLite."""
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass
import re
from .database import connect_db, DB_PATH

DAY = 86400
WINDOW_SECONDS = 7200

@dataclass(frozen=True)
class HistoryWindow:
    begin: int
    end: int
    def __post_init__(self):
        if self.end-self.begin != WINDOW_SECONDS or self.begin//DAY != (self.end-1)//DAY:
            raise ValueError('Historia musi obejmować dokładnie 2 h w jednym dniu UTC.')
    @property
    def days(self): return (self.end-self.begin)/DAY
    @property
    def hours(self): return (self.end-self.begin)/3600

def history_window(now=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None: raise ValueError('Wymagana strefa czasowa.')
    # Wczorajsza poranna próbka, zamiast niedostępnych najnowszych lotów.
    start = now.astimezone(timezone.utc).replace(hour=8,minute=0,second=0,microsecond=0)-timedelta(days=1)
    begin=int(start.timestamp())
    return HistoryWindow(begin,begin+WINDOW_SECONDS)

def normalize(row, begin, end):
    a = str(row.get('estDepartureAirport') or '').strip().upper()
    b = str(row.get('estArrivalAirport') or '').strip().upper()
    ident = str(row.get('icao24') or '').strip().lower()
    t = row.get('firstSeen')
    if a == b or not re.fullmatch(r'[A-Z0-9]{4}',a) or not re.fullmatch(r'[A-Z0-9]{4}',b) or not re.fullmatch(r'[0-9a-f]{6}',ident) or type(t) is not int or not begin <= t < end: return None
    return (ident,a,b,t)

def import_history(client, origins, window, db_path=DB_PATH, progress=lambda s:None):
    origins=tuple(sorted(set(origins)))
    if not origins: raise ValueError('Brak lotnisk.')
    begin,end=window.begin,window.end
    with connect_db(db_path) as c:
        cached=c.execute('SELECT 1 FROM imported_window WHERE begin_ts=? AND end_ts=?',(begin,end)).fetchone()
    if not cached:
        progress('Pobieranie jednego globalnego okna OpenSky (2 h)…')
        raw=client.flights(begin,end)
        if not isinstance(raw,list) or any(not isinstance(r,dict) for r in raw): raise ValueError('Niepoprawna odpowiedź historii.')
        # 404/empty may indicate the daily batch is not ready; never cache it as complete.
        if not raw: raise RuntimeError('OpenSky nie zwrócił lotów dla globalnego okna; dane mogą nie być jeszcze dostępne. Ponów później.')
        rows={v for r in raw if (v:=normalize(r,begin,end)) is not None}
        if not rows: raise RuntimeError('Brak poprawnych rekordów w globalnym oknie; model nie powstanie.')
        with connect_db(db_path) as c:
            c.executemany('INSERT OR IGNORE INTO flight_data VALUES (?,?,?,?)',rows)
            c.execute('INSERT OR IGNORE INTO imported_window VALUES (?,?,?,?)',(begin,end,len(raw),len(rows)))
    progress(f'Historia {datetime.fromtimestamp(begin,timezone.utc):%Y-%m-%d %H:%M}–{datetime.fromtimestamp(end,timezone.utc):%H:%M} UTC'+(' (cache)' if cached else ' (pobrano)'))
    return route_counts(origins,window,db_path)

def route_counts(origins,window,db_path=DB_PATH):
    wanted=set(origins)
    with connect_db(db_path) as c:
        if not c.execute('SELECT 1 FROM imported_window WHERE begin_ts=? AND end_ts=?',(window.begin,window.end)).fetchone():
            raise RuntimeError('Niekompletna historia; model nie powstanie.')
        rows=c.execute('SELECT origin,destination,COUNT(*) FROM flight_data WHERE first_seen>=? AND first_seen<? GROUP BY origin,destination',(window.begin,window.end))
        return {(a,b):n for a,b,n in rows if a in wanted and b in wanted and a!=b}
