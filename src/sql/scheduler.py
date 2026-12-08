import logging
import sys

from sql.database import create_tables
from sql.etl import run_etl

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - SCHEDULER - %(levelname)s - %(message)s',
    stream=sys.stdout
)


def run_scheduler():
    try:
        print("--- POBIERANIE DANYCH ---", flush=True)
        create_tables()
        run_etl()
        print("--- ZAKOŃCZONO POBIERANIE ---", flush=True)
    except KeyboardInterrupt:
        print("\nPrzerwane przez użytkownika.", flush=True)


if __name__ == "__main__":
    run_scheduler()