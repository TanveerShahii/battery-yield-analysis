"""Build the SQLite database from the generated CSVs.

Creates data/battery_yield.db with two tables:
  * production — one row per date x station x shift
  * defects    — one row per date x station x shift x defect type

The database is a build artifact: regenerate it any time with this script.
It is excluded from version control by .gitignore.

Usage:
    python scripts/generate_data.py   # first, if data/ is empty
    python scripts/build_db.py
"""

import os
import sqlite3

import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..")
DATA = os.path.join(ROOT, "data")
DB_PATH = os.path.join(DATA, "battery_yield.db")


def main():
    prod = pd.read_csv(os.path.join(DATA, "production.csv"))
    defects = pd.read_csv(os.path.join(DATA, "defects.csv"))

    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    con = sqlite3.connect(DB_PATH)
    prod.to_sql("production", con, index=False)
    defects.to_sql("defects", con, index=False)
    con.execute("CREATE INDEX idx_prod_date_station "
                "ON production(date, station, shift)")
    con.execute("CREATE INDEX idx_def_date_station "
                "ON defects(date, station, shift, defect_type)")
    con.commit()

    n_prod = con.execute("SELECT COUNT(*) FROM production").fetchone()[0]
    n_def = con.execute("SELECT COUNT(*) FROM defects").fetchone()[0]
    con.close()
    print(f"built {DB_PATH}")
    print(f"  production: {n_prod:,} rows")
    print(f"  defects:    {n_def:,} rows")


if __name__ == "__main__":
    main()
