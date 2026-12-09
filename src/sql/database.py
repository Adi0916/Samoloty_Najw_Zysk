"""Oddzielny cache v3; nie nadpisuje starej bazy opensky_data.db."""
from pathlib import Path
import sqlite3
import os
from contextlib import contextmanager

WORK_DIR = Path(os.environ.get('FLIGHTOPS_HOME', Path.home()/'.flightops'))
DB_PATH = WORK_DIR/'history_2h_v3.sqlite3'

@contextmanager
def connect_db(path=DB_PATH):
    path = Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    conn = sqlite3.connect(path,timeout=30)
    try:
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA journal_mode=WAL')
        conn.executescript('''
        CREATE TABLE IF NOT EXISTS flight_data (
          icao24 TEXT NOT NULL, origin TEXT NOT NULL, destination TEXT NOT NULL,
          first_seen INTEGER NOT NULL,
          PRIMARY KEY (icao24,first_seen,origin,destination));
        CREATE INDEX IF NOT EXISTS idx_flights_origin_time ON flight_data(origin,first_seen,destination);
        CREATE TABLE IF NOT EXISTS imported_window (
          begin_ts INTEGER NOT NULL, end_ts INTEGER NOT NULL,
          received INTEGER NOT NULL, accepted INTEGER NOT NULL,
          PRIMARY KEY (begin_ts,end_ts));
        ''')
        with conn: yield conn
    finally: conn.close()
