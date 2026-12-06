"""Generate synthetic battery-cell production data.

All data is SYNTHETIC — generated from a fixed random seed (42) for
reproducibility. It is inspired by battery-cell manufacturing (electrode
coating -> calendering -> slitting -> cell assembly -> formation -> pack)
but contains no real production data from any employer.

Story baked into the data (the analysis in scripts/analyze.py finds it):
  * Baseline overall yield is ~97.5-98%, target is 97%.
  * From 2026-10-12 to 2026-11-01 the Slitting station on Night shift (C)
    suffers a yield dip: tab-misalignment defects spike (worn slitter
    blade / miscalibrated guide). A blade replacement on 2026-11-02
    restores baseline yield.

Outputs (written to ../data/):
  * production.csv — one row per date x station x shift
  * defects.csv    — one row per date x station x shift x defect type

Usage:
    python scripts/generate_data.py [--seed 42] [--days 90]
"""

import argparse
import csv
import datetime as dt
import os
import random

import numpy as np

SEED = 42
START_DATE = dt.date(2026, 9, 1)
DAYS = 90

STATIONS = [
    # name, units/shift, baseline defect rate, cycle time (s/unit),
    # base downtime (min/shift), defect mix {type: share}
    ("Electrode Coating", 2200, 0.023, 1.8, 25,
     {"Coating defect": 0.45, "Contamination": 0.25,
      "Electrode crack": 0.20, "Dimensional out-of-spec": 0.10}),
    ("Calendering", 2100, 0.019, 1.6, 20,
     {"Electrode crack": 0.35, "Dimensional out-of-spec": 0.30,
      "Contamination": 0.20, "Coating defect": 0.15}),
    ("Slitting", 2000, 0.015, 1.4, 18,
     {"Tab misalignment": 0.30, "Electrode crack": 0.30,
      "Dimensional out-of-spec": 0.25, "Contamination": 0.15}),
    ("Cell Assembly", 1800, 0.021, 4.2, 35,
     {"Weld failure": 0.40, "Tab misalignment": 0.30,
      "Contamination": 0.15, "Separator wrinkle": 0.15}),
    ("Formation", 1700, 0.009, 6.0, 30,
     {"Electrolyte leak": 0.40, "Contamination": 0.30,
      "Weld failure": 0.15, "Dimensional out-of-spec": 0.15}),
    ("Pack", 1600, 0.007, 3.5, 15,
     {"Weld failure": 0.30, "Contamination": 0.25,
      "Dimensional out-of-spec": 0.25, "Electrolyte leak": 0.20}),
]

SHIFTS = [
    ("A", "Day", 1.00),
    ("B", "Swing", 1.05),
    ("C", "Night", 1.15),
]
TEAMS = ["Team Alpha", "Team Bravo", "Team Charlie", "Team Delta"]

# Incident window: Slitting, Night shift, tab-misalignment spike.
INCIDENT_START = dt.date(2026, 10, 12)
INCIDENT_END = dt.date(2026, 11, 1)      # blade replaced 2026-11-02
INCIDENT_STATION = "Slitting"
INCIDENT_SHIFT = "C"
INCIDENT_DEFECT_RATE = 0.046             # vs 0.015 baseline
INCIDENT_TAB_SHARE = 0.60                # vs 0.30 baseline


def generate(seed: int = SEED, days: int = DAYS):
    rng = np.random.default_rng(seed)
    random.seed(seed)

    prod_rows = []
    defect_rows = []

    for day_idx in range(days):
        date = START_DATE + dt.timedelta(days=day_idx)
        weekend = date.weekday() >= 5
        volume_factor = 0.85 if weekend else 1.0

        for name, base_units, base_rate, base_cycle, base_dt, mix in STATIONS:
            for shift_idx, (shift, shift_name, shift_mult) in enumerate(SHIFTS):
                units = int(base_units * volume_factor
                            * rng.normal(1.0, 0.08))
                units = max(units, 100)

                rate = base_rate * shift_mult
                tab_share = mix.get("Tab misalignment", 0.0)
                cycle = base_cycle * rng.normal(1.0, 0.05)
                downtime = base_dt * rng.exponential(1.0)

                # Occasional unplanned breakdown (+60-180 min).
                if rng.random() < 0.02:
                    downtime += rng.uniform(60, 180)

                in_incident = (INCIDENT_START <= date <= INCIDENT_END
                               and name == INCIDENT_STATION
                               and shift == INCIDENT_SHIFT)
                if in_incident:
                    rate = INCIDENT_DEFECT_RATE * shift_mult
                    tab_share = INCIDENT_TAB_SHARE
                    cycle *= 1.08          # rework slows the line
                    downtime += rng.uniform(5, 25)  # blade adjustments

                total_defects = int(rng.binomial(units, min(rate, 0.2)))
                good = units - total_defects

                team = TEAMS[(day_idx + shift_idx) % len(TEAMS)]

                prod_rows.append({
                    "date": date.isoformat(),
                    "shift": shift,
                    "shift_name": shift_name,
                    "station": name,
                    "operator_team": team,
                    "units_produced": units,
                    "good_units": good,
                    "defective_units": total_defects,
                    "yield_pct": round(100 * good / units, 2),
                    "cycle_time_sec": round(cycle, 2),
                    "downtime_min": round(downtime, 1),
                })

                # Split defects across types (multinomial on the mix).
                if total_defects > 0:
                    types = list(mix.keys())
                    shares = np.array([mix[t] for t in types], dtype=float)
                    if "Tab misalignment" in mix and in_incident:
                        shares[types.index("Tab misalignment")] = tab_share
                        shares /= shares.sum()
                    counts = rng.multinomial(total_defects, shares)
                    for defect_type, count in zip(types, counts):
                        if count > 0:
                            defect_rows.append({
                                "date": date.isoformat(),
                                "shift": shift,
                                "station": name,
                                "defect_type": defect_type,
                                "count": int(count),
                            })

    return prod_rows, defect_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--days", type=int, default=DAYS)
    args = parser.parse_args()

    out_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    os.makedirs(out_dir, exist_ok=True)

    prod_rows, defect_rows = generate(seed=args.seed, days=args.days)

    with open(os.path.join(out_dir, "production.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(prod_rows[0].keys()))
        w.writeheader()
        w.writerows(prod_rows)

    with open(os.path.join(out_dir, "defects.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(defect_rows[0].keys()))
        w.writeheader()
        w.writerows(defect_rows)

    total_units = sum(r["units_produced"] for r in prod_rows)
    total_good = sum(r["good_units"] for r in prod_rows)
    print(f"seed={args.seed} days={args.days}")
    print(f"production rows: {len(prod_rows):,}")
    print(f"defect rows:     {len(defect_rows):,}")
    print(f"total units:     {total_units:,}")
    print(f"overall yield:   {100 * total_good / total_units:.2f}%")
    print(f"files written to {os.path.abspath(out_dir)}")


if __name__ == "__main__":
    main()
