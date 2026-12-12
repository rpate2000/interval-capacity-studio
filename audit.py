"""Independently reproduce day-minus-7 holdout baseline metrics with SQLite."""
import csv
import gzip
import sqlite3
import sys
from pathlib import Path


def run(path):
    with sqlite3.connect(":memory:") as con, gzip.open(path, "rt", newline="") as raw:
        con.execute("""CREATE TABLE intervals(observed_date TEXT, site INTEGER,
            cohort TEXT, interval INTEGER, campaign_planned INTEGER, arrivals INTEGER,
            actual_aht_seconds INTEGER, PRIMARY KEY(observed_date, site, interval)) WITHOUT ROWID""")
        reader = csv.reader(raw)
        next(reader)
        con.executemany("INSERT INTO intervals VALUES (?, ?, ?, ?, ?, ?, ?)", reader)
        return con.execute(Path(__file__).with_name("audit.sql").read_text()).fetchall()


if __name__ == "__main__":
    print("Cohort | Holdout site intervals | Arrivals | Absolute error | Signed error | WAPE %")
    for row in run(sys.argv[1]):
        print(*row, sep=" | ")
