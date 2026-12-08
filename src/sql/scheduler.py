import time
import schedule
import logging
import sys

from sql.database import create_tables
from sql.etl import run_etl

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - SCHEDULER - %(levelname)s - %(message)s',
    stream=sys.stdout
)

def start_scheduler():
    try:
        print("--- START SCHEDULERA ---", flush=True)
        create_tables()
        run_etl()

        schedule.clear()
        schedule.every(10).minutes.do(run_etl)

        print("--- Waiting for next execution ---", flush=True)

        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        schedule.clear()
        print("\nScheduler stopped by user.", flush=True)

if __name__ == "__main__":
    start_scheduler()