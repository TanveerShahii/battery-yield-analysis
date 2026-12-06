"""Build notebooks/battery_yield_analysis.ipynb.

The notebook mirrors scripts/analyze.py in a readable, cell-by-cell form
for viewing on GitHub. It is generated (not hand-edited) so the code
cells stay in sync with the analysis script.

Usage:
    python scripts/build_notebook.py
"""

import json
import os

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "notebooks", "battery_yield_analysis.ipynb")


def md(text):
    return {"cell_type": "markdown", "metadata": {},
            "source": text.splitlines(True)}


def code(text):
    return {"cell_type": "code", "execution_count": None,
            "metadata": {}, "outputs": [],
            "source": text.splitlines(True)}


CELLS = [
    md("""# Battery Cell Production Yield Analysis

**Synthetic data** — 90 days of production (Sep 1 – Nov 29, 2026) across six
stations and three shifts, generated with a fixed seed
(`scripts/generate_data.py`). Inspired by battery-cell manufacturing; no
real production data from any employer.

**Question:** overall yield is 98.23% against a 97% target — so why did
one station lose ~1,400 units in three weeks?

**Tools:** Python, pandas, matplotlib, seaborn, SQLite.
"""),
    code("""import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

plt.rcParams.update({"figure.dpi": 120, "axes.grid": True, "grid.alpha": 0.3})
TARGET = 97.0

prod = pd.read_csv("data/production.csv", parse_dates=["date"])
defects = pd.read_csv("data/defects.csv", parse_dates=["date"])
print(f"{len(prod):,} production rows | {len(defects):,} defect rows")
print(f"Overall yield: {100 * prod['good_units'].sum() / prod['units_produced'].sum():.2f}%")
"""),
    md("""## 1. Daily yield trend

Plant-wide yield never drops below the 97% target — the headline number
looks healthy. The worst day (Oct 17, 97.94%) sits inside a three-week
dip that the station-level views below explain.
"""),
    code("""daily = prod.groupby("date").agg(units=("units_produced", "sum"),
                                     good=("good_units", "sum"))
daily["yield"] = 100 * daily["good"] / daily["units"]
daily["yield_7d"] = daily["yield"].rolling(7, min_periods=1).mean()

daily[["yield", "yield_7d"]].plot(figsize=(10, 4), color=["#7f8c8d", "#1f3a5f"])
plt.axhline(TARGET, color="#c0392b", ls="--", label="Target 97%")
plt.title("Overall daily yield vs target")
plt.ylabel("Yield (%)")
plt.legend()
plt.show()
"""),
    md("""## 2. Yield by station and shift

Electrode Coating is the weakest station overall (97.58%) and Night shift
is the weakest shift (97.99%). But the station × shift heatmap averages
the whole 90 days — a three-week incident inside one cell gets diluted,
which is why the time dimension matters.
"""),
    code("""by_station = prod.groupby("station").agg(units=("units_produced", "sum"),
                                              good=("good_units", "sum"))
by_station["yield"] = 100 * by_station["good"] / by_station["units"]
by_station.sort_values("yield").plot(kind="barh", y="yield",
                                     legend=False, figsize=(8, 4), color="#1f3a5f")
plt.axvline(TARGET, color="#c0392b", ls="--", label="Target 97%")
plt.title("Yield by station (%)")
plt.xlabel("Yield (%)")
plt.legend()
plt.show()

g = prod.groupby(["station", "shift"]).agg(units=("units_produced", "sum"),
                                           good=("good_units", "sum"))
pivot = (100 * g["good"] / g["units"]).unstack()
sns.heatmap(pivot, annot=True, fmt=".2f", cmap="RdYlGn", vmin=94, vmax=100)
plt.title("Yield by station and shift (%)")
plt.show()
"""),
    md("""## 3. Defect Pareto

No single defect type dominates: the top 3 (contamination, electrode
crack, dimensional) are 54% of all defects, and it takes the top 5 to
reach 80%. That means broad process control matters — but one defect
type, tab misalignment, tells the incident story in section 5.
"""),
    code("""pareto = defects.groupby("defect_type")["count"].sum().sort_values(ascending=False)
pareto = pareto.reset_index()
pareto["cum_pct"] = 100 * pareto["count"].cumsum() / pareto["count"].sum()

fig, ax = plt.subplots(figsize=(9, 4))
ax.bar(pareto["defect_type"], pareto["count"], color="#1f3a5f")
ax2 = ax.twinx()
ax2.plot(pareto["defect_type"], pareto["cum_pct"], color="#c0392b", marker="o")
ax2.axhline(80, color="#c0392b", ls=":")
ax2.set_ylim(0, 105)
ax.set_ylabel("Cumulative % of defects")
ax.set_ylabel("Defect count")
ax.tick_params(axis="x", rotation=30)
plt.title("Defect Pareto")
plt.show()
pareto
"""),
    md("""## 4. Control chart — Slitting, Night shift

Limits are set from the in-control baseline (Sep 1 – Oct 11): mean
98.27%, σ 0.26, so LCL = 97.47%. **All 21 days of the incident window
fall below the lower control limit.** The plant-wide chart never goes
out of control — the signal only exists at cell level.
"""),
    code("""slit_c = prod[(prod["station"] == "Slitting") & (prod["shift"] == "C")]
slit_daily = slit_c.groupby("date").agg(units=("units_produced", "sum"),
                                        good=("good_units", "sum"))
slit_daily["yield"] = 100 * slit_daily["good"] / slit_daily["units"]
base = slit_daily[slit_daily.index < "2026-10-12"]["yield"]
mean, sd = base.mean(), base.std(ddof=1)
ucl, lcl = mean + 3 * sd, mean - 3 * sd
print(f"Baseline mean {mean:.2f}% | UCL {ucl:.2f}% | LCL {lcl:.2f}%")
print(f"Days below LCL: {(slit_daily['yield'] < lcl).sum()}")

slit_daily["yield"].plot(figsize=(10, 4), color="#1f3a5f")
plt.axvspan(pd.Timestamp("2026-10-12"), pd.Timestamp("2026-11-01"),
            color="#c0392b", alpha=0.12)
plt.axhline(mean, color="#1e8449", label=f"Baseline mean {mean:.2f}%")
plt.axhline(ucl, color="#d35400", ls="--", label=f"UCL {ucl:.2f}%")
plt.axhline(lcl, color="#d35400", ls="--", label=f"LCL {lcl:.2f}%")
plt.axhline(TARGET, color="#c0392b", ls=":", label="Target 97%")
plt.title("Control chart — Slitting, Night shift daily yield")
plt.ylabel("Yield (%)")
plt.legend(fontsize=8)
plt.show()
"""),
    md("""## 5. Downtime — not the yield driver

Cell Assembly carries the most downtime (167 hrs, mostly changeovers),
but daily downtime barely correlates with daily yield (r ≈ -0.05).
Downtime is a cost problem here, not the yield problem.
"""),
    code("""dt = prod.groupby("station")["downtime_min"].sum() / 60
dt.sort_values().plot(kind="barh", figsize=(8, 4), color="#1f3a5f")
plt.title("Total downtime by station (hours, 90 days)")
plt.xlabel("Hours")
plt.show()

daily_dt = prod.groupby("date")["downtime_min"].sum()
print(f"Correlation, daily downtime vs daily yield: "
      f"{daily_dt.corr(daily['yield']):.2f}")
"""),
    md("""## 6. Root cause — Slitting, Night shift, Oct 12 – Nov 1

| Window | Slitting-C yield | Tab misalignment share |
|---|---|---|
| Before (Sep 1 – Oct 11) | 98.27% | 29% of defects |
| During (Oct 12 – Nov 1) | **94.75%** | **47% of defects** |
| After (Nov 2 – Nov 29) | 98.14% | 27% of defects |

One station, one shift, one defect type — and yield reverts the day
after the blade replacement. ~1,400 excess defects vs the baseline
rate, a 3.52 percentage-point drop.

**DMAIC recommendation:** put slitter blades on a usage-based change
schedule (not calendar), add a first-article tab-position check at the
start of Night shift, and alert when Slitting-C yield is below 97% for
2 consecutive days. Audit blade-change compliance weekly for 90 days.
"""),
    code("""for label, (lo, hi) in {"Before": ("2026-09-01", "2026-10-11"),
                            "During": ("2026-10-12", "2026-11-01"),
                            "After": ("2026-11-02", "2026-11-29")}.items():
    w = slit_c[(slit_c["date"] >= lo) & (slit_c["date"] <= hi)]
    y = 100 * w["good_units"].sum() / w["units_produced"].sum()
    print(f"{label}: Slitting-C yield {y:.2f}% over {len(w)} shifts")

slit_daily["yield"].plot(figsize=(10, 4), color="#1f3a5f")
plt.axvspan(pd.Timestamp("2026-10-12"), pd.Timestamp("2026-11-01"),
            color="#c0392b", alpha=0.15, label="Incident window")
plt.axhline(TARGET, color="#c0392b", ls=":", label="Target 97%")
plt.title("Slitting, Night shift — daily yield")
plt.ylabel("Yield (%)")
plt.legend()
plt.show()
"""),
]


def main():
    nb = {
        "cells": CELLS,
        "metadata": {
            "kernelspec": {"display_name": "Python 3",
                           "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.12"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(nb, f, indent=1)
    print(f"wrote {OUT} ({len(CELLS)} cells)")


if __name__ == "__main__":
    main()
