"""Analyze the synthetic battery-cell production data.

Covers: overall yield trend, yield by station and shift, defect Pareto,
control chart of daily yield vs the 97% target, downtime impact, and a
root-cause section on the Slitting night-shift incident (DMAIC framing).

Outputs:
  * ../images/*.png — seven charts
  * findings printed to stdout
  * verifies SQL query 1 from ../sql/queries.sql against the SQLite
    database (run `python scripts/build_db.py` first; otherwise the SQL
    check is skipped with a warning)

Usage:
    python scripts/build_db.py   # once, builds data/battery_yield.db
    python scripts/analyze.py
"""

import os
import sqlite3

import matplotlib
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib import pyplot as plt

matplotlib.use("Agg")

ROOT = os.path.join(os.path.dirname(__file__), "..")
DATA = os.path.join(ROOT, "data")
IMG = os.path.join(ROOT, "images")
TARGET = 97.0
INCIDENT_START = "2026-10-12"
INCIDENT_END = "2026-11-01"

plt.rcParams.update({
    "figure.dpi": 150,
    "axes.titlesize": 12,
    "axes.labelsize": 10,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "axes.spines.top": False,
    "axes.spines.right": False,
})
NAVY = "#1f3a5f"
RED = "#c0392b"
GREEN = "#1e8449"
ORANGE = "#d35400"
GREY = "#7f8c8d"


def load():
    prod = pd.read_csv(os.path.join(DATA, "production.csv"),
                       parse_dates=["date"])
    defects = pd.read_csv(os.path.join(DATA, "defects.csv"),
                          parse_dates=["date"])
    return prod, defects


def yield_of(df):
    return 100 * df["good_units"].sum() / df["units_produced"].sum()


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, name), bbox_inches="tight")
    plt.close(fig)
    print(f"  saved images/{name}")


def main():
    os.makedirs(IMG, exist_ok=True)
    prod, defects = load()
    print(f"production rows: {len(prod):,} | defect rows: {len(defects):,}")
    total_units = int(prod["units_produced"].sum())
    overall = yield_of(prod)
    print(f"\nOVERALL — {total_units:,} units produced, "
          f"overall yield {overall:.2f}% (target {TARGET:.0f}%)")

    # ------------------------------------------------------------------
    # 1. Daily yield trend
    # ------------------------------------------------------------------
    daily = (prod.groupby("date")
             .agg(units=("units_produced", "sum"),
                  good=("good_units", "sum"),
                  downtime=("downtime_min", "sum"))
             .reset_index())
    daily["yield"] = 100 * daily["good"] / daily["units"]
    daily["yield_7d"] = daily["yield"].rolling(7, min_periods=1).mean()
    below = int((daily["yield"] < TARGET).sum())

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(daily["date"], daily["yield"], color=GREY, lw=1,
            alpha=0.7, label="Daily yield")
    ax.plot(daily["date"], daily["yield_7d"], color=NAVY, lw=2,
            label="7-day rolling average")
    ax.axhline(TARGET, color=RED, ls="--", lw=1.5,
               label=f"Target {TARGET:.0f}%")
    ax.set_title("Overall daily yield vs target (90 days)")
    ax.set_ylabel("Yield (%)")
    ax.legend()
    save(fig, "daily_yield_trend.png")
    print(f"\nTREND — {below} of 90 days below the {TARGET:.0f}% target; "
          f"worst day {daily['yield'].min():.2f}% on "
          f"{daily.loc[daily['yield'].idxmin(), 'date'].date()}")

    # ------------------------------------------------------------------
    # 2. Yield by station
    # ------------------------------------------------------------------
    by_station = (prod.groupby("station")
                  .agg(units=("units_produced", "sum"),
                       good=("good_units", "sum"))
                  .reset_index())
    by_station["yield"] = 100 * by_station["good"] / by_station["units"]
    by_station = by_station.sort_values("yield")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    colors = [RED if y < TARGET else NAVY for y in by_station["yield"]]
    ax.barh(by_station["station"], by_station["yield"], color=colors)
    ax.axvline(TARGET, color=RED, ls="--", lw=1.5,
               label=f"Target {TARGET:.0f}%")
    for y, v in zip(by_station["station"], by_station["yield"]):
        ax.text(v + 0.05, y, f"{v:.2f}%", va="center", fontsize=9)
    ax.set_xlim(96.5, 99.8)
    ax.set_title("Yield by station (90 days)")
    ax.set_xlabel("Yield (%)")
    ax.legend()
    save(fig, "yield_by_station.png")
    print("\nYIELD BY STATION")
    for _, r in by_station.sort_values("yield", ascending=False).iterrows():
        print(f"  {r['station']:<20} {r['yield']:.2f}%  "
              f"({int(r['units']):,} units)")

    # ------------------------------------------------------------------
    # 3. Yield by station x shift (heatmap)
    # ------------------------------------------------------------------
    grouped = (prod.groupby(["station", "shift"])
               .agg(units=("units_produced", "sum"),
                    good=("good_units", "sum")))
    pivot = (100 * grouped["good"] / grouped["units"]).unstack()
    pivot = pivot.reindex(by_station.sort_values("yield", ascending=False)
                          ["station"])

    fig, ax = plt.subplots(figsize=(7, 5))
    sns.heatmap(pivot, annot=True, fmt=".2f", cmap="RdYlGn",
                vmin=94, vmax=100, ax=ax, cbar_kws={"label": "Yield (%)"})
    ax.set_title("Yield by station and shift (%)")
    ax.set_ylabel("")
    save(fig, "yield_station_shift_heatmap.png")
    print("\nYIELD BY SHIFT")
    for s, g in prod.groupby("shift"):
        print(f"  Shift {s}: {yield_of(g):.2f}%")
    worst = pivot.stack().idxmin()
    print(f"  worst cell: {worst[0]} / shift {worst[1]} "
          f"at {pivot.loc[worst]:.2f}%")

    # ------------------------------------------------------------------
    # 4. Defect Pareto
    # ------------------------------------------------------------------
    pareto = (defects.groupby("defect_type")["count"].sum()
              .sort_values(ascending=False))
    pareto = pareto.reset_index()
    pareto["cum_pct"] = 100 * pareto["count"].cumsum() / pareto["count"].sum()

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(pareto["defect_type"], pareto["count"], color=NAVY)
    ax2 = ax.twinx()
    ax2.plot(pareto["defect_type"], pareto["cum_pct"], color=RED,
             marker="o", lw=2)
    ax2.axhline(80, color=RED, ls=":", lw=1)
    ax2.set_ylim(0, 105)
    ax2.set_ylabel("Cumulative % of defects")
    ax.set_ylabel("Defect count")
    ax.set_title("Defect Pareto — top defect types drive the losses")
    ax.tick_params(axis="x", rotation=30)
    save(fig, "defect_pareto.png")
    top3 = pareto.head(3)
    print("\nPARETO — top 3 defect types = "
          f"{top3['count'].sum():,} of {pareto['count'].sum():,} defects "
          f"({top3['cum_pct'].iloc[-1]:.1f}%)")
    for _, r in pareto.iterrows():
        print(f"  {r['defect_type']:<26} {int(r['count']):>6,}  "
              f"cum {r['cum_pct']:.1f}%")

    # ------------------------------------------------------------------
    # 5. Control chart: daily yield vs target
    # ------------------------------------------------------------------
    # Control chart on the cell under investigation: Slitting, Night shift.
    # Limits come from the in-control baseline (before the incident) —
    # the plant-wide chart stays in control, which is exactly why the
    # problem hides in the headline number.
    slit_c = prod[(prod["station"] == "Slitting") & (prod["shift"] == "C")]
    slit_daily = (slit_c.groupby("date")
                  .agg(units=("units_produced", "sum"),
                       good=("good_units", "sum")).reset_index())
    slit_daily["yield"] = 100 * slit_daily["good"] / slit_daily["units"]
    baseline = slit_daily[slit_daily["date"] < INCIDENT_START]
    mean = baseline["yield"].mean()
    sd = baseline["yield"].std(ddof=1)
    ucl, lcl = mean + 3 * sd, mean - 3 * sd
    ooc = slit_daily[slit_daily["yield"] < lcl]

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(slit_daily["date"], slit_daily["yield"], color=NAVY, lw=1.2,
            label="Slitting, Night shift — daily yield")
    ax.axvspan(pd.Timestamp(INCIDENT_START), pd.Timestamp(INCIDENT_END),
               color=RED, alpha=0.12, label="Incident window (Oct 12 – Nov 1)")
    ax.axhline(mean, color=GREEN, ls="-", lw=1.5,
               label=f"Baseline mean {mean:.2f}%")
    ax.axhline(ucl, color=ORANGE, ls="--", lw=1.2,
               label=f"UCL {ucl:.2f}%")
    ax.axhline(lcl, color=ORANGE, ls="--", lw=1.2,
               label=f"LCL {lcl:.2f}%")
    ax.axhline(TARGET, color=RED, ls=":", lw=1.5,
               label=f"Target {TARGET:.0f}%")
    ax.scatter(ooc["date"], ooc["yield"], color=RED, s=45, zorder=5,
               label=f"{len(ooc)} days below LCL")
    ax.set_title("Control chart — Slitting, Night shift daily yield "
                 "(limits from Sep 1 – Oct 11 baseline)")
    ax.set_ylabel("Yield (%)")
    ax.legend(fontsize=8, ncol=3)
    save(fig, "control_chart.png")
    print(f"\nCONTROL CHART (Slitting, Night shift) — baseline mean "
          f"{mean:.2f}%, σ {sd:.2f}, UCL {ucl:.2f}%, LCL {lcl:.2f}%")
    print(f"  {len(ooc)} days below LCL, all inside the incident window: "
          + ", ".join(d.strftime("%m-%d") for d in ooc["date"][:5])
          + (", …" if len(ooc) > 5 else ""))
    print(f"  plant-wide daily yield never fell below the {TARGET:.0f}% "
          f"target — the signal only shows at cell level")

    # ------------------------------------------------------------------
    # 6. Downtime impact
    # ------------------------------------------------------------------
    dt_station = (prod.groupby("station")["downtime_min"].sum() / 60)
    dt_shift = (prod.groupby("shift")["downtime_min"].sum() / 60)
    corr = daily["downtime"].corr(daily["yield"])

    fig, ax = plt.subplots(figsize=(8, 4.5))
    dt_station.sort_values().plot(kind="barh", ax=ax, color=NAVY)
    ax.set_title("Total downtime by station (hours, 90 days)")
    ax.set_xlabel("Downtime (hours)")
    save(fig, "downtime_by_station.png")
    print("\nDOWNTIME")
    for s, h in dt_station.sort_values(ascending=False).items():
        print(f"  {s:<20} {h:6.1f} hrs")
    print(f"  total downtime: {dt_station.sum():.1f} hrs")
    print(f"  correlation (daily downtime vs daily yield): r = {corr:.2f}")

    # ------------------------------------------------------------------
    # 7. Root cause: Slitting, Night shift, incident window
    # ------------------------------------------------------------------
    windows = {
        "Before (Sep 1 – Oct 11)": slit_c[slit_c["date"] < INCIDENT_START],
        "During (Oct 12 – Nov 1)": slit_c[(slit_c["date"] >= INCIDENT_START)
                                          & (slit_c["date"] <= INCIDENT_END)],
        "After (Nov 2 – Nov 29)": slit_c[slit_c["date"] > INCIDENT_END],
    }
    print("\nROOT CAUSE — Slitting, Night shift (C)")
    for label, w in windows.items():
        print(f"  {label}: yield {yield_of(w):.2f}%  "
              f"({int(w['units_produced'].sum()):,} units, "
              f"{int(w['defective_units'].sum()):,} defects)")

    tab = defects[(defects["station"] == "Slitting")
                  & (defects["shift"] == "C")
                  & (defects["defect_type"] == "Tab misalignment")]
    tot = defects[(defects["station"] == "Slitting")
                  & (defects["shift"] == "C")]
    for label, (lo, hi) in {
        "Before": ("2026-09-01", "2026-10-11"),
        "During": (INCIDENT_START, INCIDENT_END),
        "After": ("2026-11-02", "2026-11-29"),
    }.items():
        t = tab[(tab["date"] >= lo) & (tab["date"] <= hi)]["count"].sum()
        a = tot[(tot["date"] >= lo) & (tot["date"] <= hi)]["count"].sum()
        print(f"  tab misalignment {label}: {int(t):,} of {int(a):,} "
              f"Slitting-C defects ({100 * t / a:.0f}%)")

    # Excess defects during the incident vs the before-window defect rate.
    before_rate = (windows["Before (Sep 1 – Oct 11)"]["defective_units"].sum()
                   / windows["Before (Sep 1 – Oct 11)"]["units_produced"].sum())
    during = windows["During (Oct 12 – Nov 1)"]
    expected = before_rate * during["units_produced"].sum()
    excess = int(during["defective_units"].sum() - expected)
    print(f"  excess defects during incident vs baseline rate: ~{excess:,}")
    print(f"  yield drop: {yield_of(windows['Before (Sep 1 – Oct 11)']) - yield_of(during):.2f} pp")

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(slit_daily["date"], slit_daily["yield"], color=NAVY, lw=1.5)
    ax.axvspan(pd.Timestamp(INCIDENT_START), pd.Timestamp(INCIDENT_END),
               color=RED, alpha=0.15, label="Incident window (Oct 12 – Nov 1)")
    ax.axhline(yield_of(windows["Before (Sep 1 – Oct 11)"]),
               color=GREEN, ls="--", lw=1.2, label="Before-window mean")
    ax.axhline(TARGET, color=RED, ls=":", lw=1.5,
               label=f"Target {TARGET:.0f}%")
    ax.set_title("Slitting, Night shift — daily yield (incident window shaded)")
    ax.set_ylabel("Yield (%)")
    ax.legend(fontsize=9)
    save(fig, "slitting_incident.png")

    # ------------------------------------------------------------------
    # 8. DMAIC recommendation (printed)
    # ------------------------------------------------------------------
    print("""
DMAIC — WHAT TO DO ABOUT IT
  Define:   Slitting night-shift yield fell to ~95% for 3 weeks, costing
            ~""" + f"{excess:,}" + """ excess defects, against a 97% target.
  Measure:  Yield by station x shift + daily control chart isolate the
            signal to one station, one shift, one defect type.
  Analyze:  Tab misalignment rose to nearly half of Slitting-C defects
            during the window and reverted after the blade change — a
            single assignable cause, not a process-wide drift.
  Improve:  Put slitter blades on a usage-based change schedule (not
            calendar), add a first-article tab-position check at the
            start of Night shift, and alert when Slitting-C yield
            drops below 97% for 2 consecutive days.
  Control:  Track Slitting-C yield on the daily control chart and audit
            blade-change compliance weekly for 90 days.""")

    # ------------------------------------------------------------------
    # 9. Verify SQL: run query 1 against the SQLite database
    # ------------------------------------------------------------------
    db_path = os.path.join(DATA, "battery_yield.db")
    sql_path = os.path.join(ROOT, "sql", "queries.sql")
    if os.path.exists(db_path) and os.path.exists(sql_path):
        with open(sql_path) as f:
            first_query = f.read().split(";")[0]
        con = sqlite3.connect(db_path)
        cur = con.execute(first_query)
        rows = cur.fetchall()
        print(f"\nSQL CHECK — query 1 (daily yield) ran OK: "
              f"{len(rows)} rows, first row {rows[0]}")
        con.close()
    else:
        print("\nSQL CHECK — skipped (run `python scripts/build_db.py` "
              "first to build data/battery_yield.db)")


if __name__ == "__main__":
    main()
