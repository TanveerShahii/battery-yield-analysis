# Battery Cell Production Yield Analysis

A manufacturing data analysis project: 90 days of production across six
battery-cell stations, asking why one station lost ~1,400 units in three
weeks while the plant-wide yield still looked fine.

> **All data is synthetic.** It was generated with a fixed random seed
> (`scripts/generate_data.py`, seed 42) and is inspired by battery-cell
> manufacturing — electrode coating, calendering, slitting, cell
> assembly, formation, pack. It contains no real production data from
> any employer, and no finding here describes a real plant.

## The question

Overall yield over the 90 days is **98.23%** against a **97% target** —
on paper, a healthy line. But the station-level view tells a different
story: Slitting on Night shift fell to **94.75%** for three weeks
(Oct 12 – Nov 1, 2026), and the plant-wide average hid it because that
cell is only ~1/18th of daily volume.

## Key findings

**1. The headline number hides the problem.**
Plant-wide daily yield never fell below the 97% target (worst day:
97.94% on Oct 17). The signal only appears when yield is broken down
by station × shift.

**2. One station, one shift, one defect type.**
Slitting, Night shift (C):

| Window | Yield | Tab misalignment share of defects |
|---|---|---|
| Before (Sep 1 – Oct 11) | 98.27% | 29% |
| During (Oct 12 – Nov 1) | **94.75%** | **47%** |
| After (Nov 2 – Nov 29) | 98.14% | 27% |

Yield dropped **3.52 percentage points**, costing **~1,404 excess
defects** vs the baseline defect rate, and reverted the day after the
blade replacement — a single assignable cause, not process-wide drift.
The worst single shift was Oct 31 at 93.89%.

**3. The control chart catches it — at cell level.**
With limits set from the Sep 1 – Oct 11 baseline (mean 98.27%,
σ 0.26, LCL 97.47%), **all 21 incident days fall below the lower
control limit**. The plant-wide chart never goes out of control.

**4. No single defect dominates the Pareto.**
Contamination (10,585), electrode crack (9,438) and dimensional
out-of-spec (8,361) are the top three — 54.4% of all 52,179 defects.
It takes the top five types to reach 80%, so broad process control
matters alongside the single-issue fix.

**5. Downtime is not the yield driver here.**
Total downtime was 700.6 hours (Cell Assembly highest at 167.0 hrs,
mostly changeovers), but daily downtime barely correlates with daily
yield (r = −0.05). Downtime is a cost problem in this dataset, not the
yield problem.

**6. Night shift runs weakest overall.**
Yield by shift: Day (A) 98.40%, Swing (B) 98.29%, Night (C) 97.99%.
Weakest station overall is Electrode Coating at 97.58%; strongest is
Pack at 99.26%.

## What I would do about it (DMAIC)

- **Define:** Slitting night-shift yield fell to ~95% for 3 weeks,
  costing ~1,400 excess defects against a 97% target.
- **Measure:** yield by station × shift plus a daily control chart
  isolate the signal to one station, one shift, one defect type.
- **Analyze:** tab misalignment rose to nearly half of Slitting-C
  defects during the window and reverted after the blade change.
- **Improve:** put slitter blades on a usage-based change schedule
  (not calendar), add a first-article tab-position check at the start
  of Night shift, and alert when Slitting-C yield is below 97% for
  2 consecutive days.
- **Control:** track Slitting-C yield on the daily control chart and
  audit blade-change compliance weekly for 90 days.

## Methods & tools

- **Python / pandas** — data generation, aggregation, yield and
  control-limit calculations
- **matplotlib / seaborn** — trend, Pareto, heatmap, and control charts
- **SQLite + SQL** — MES-style queries over the same data
  (`sql/queries.sql`, 7 queries: daily yield, yield by station/shift,
  defect Pareto, worst shifts, downtime summary, incident deep-dive)
- **DMAIC / SPC** — control charts (mean ± 3σ), Pareto analysis

## Dataset

| File | Rows | Contents |
|---|---|---|
| `data/production.csv` | 1,620 | One row per date × station × shift: units produced, good/defective units, yield %, cycle time, downtime, operator team |
| `data/defects.csv` | 6,333 | One row per date × station × shift × defect type: defect counts |

- **Period:** Sep 1 – Nov 29, 2026 (90 days)
- **Stations:** Electrode Coating, Calendering, Slitting, Cell Assembly,
  Formation, Pack
- **Shifts:** A (Day), B (Swing), C (Night)
- **Volume:** 2,941,077 units produced, 52,179 defects
- **Generator:** `scripts/generate_data.py`, fixed seed 42 — re-running
  it reproduces the exact same dataset

## How to run

```bash
git clone https://github.com/tanveer.shahii/battery-yield-analysis.git
cd battery-yield-analysis

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

python scripts/generate_data.py  # regenerate the data (seed 42)
python scripts/build_db.py       # build data/battery_yield.db (SQLite)
python scripts/analyze.py        # run the analysis, save charts to images/
```

Or open `notebooks/battery_yield_analysis.ipynb` — the same analysis
in notebook form, runnable top to bottom from the repo root.

To run a single SQL query:

```bash
sqlite3 data/battery_yield.db < sql/queries.sql
```

## Repo structure

```
battery-yield-analysis/
├── README.md
├── LICENSE
├── requirements.txt
├── data/
│   ├── production.csv
│   └── defects.csv
├── scripts/
│   ├── generate_data.py   # synthetic data generator (seed 42)
│   ├── build_db.py        # builds the SQLite database
│   ├── analyze.py         # full analysis + charts + SQL check
│   └── build_notebook.py  # generates the notebook from the analysis
├── notebooks/
│   └── battery_yield_analysis.ipynb
├── sql/
│   └── queries.sql        # 7 MES-style queries
└── images/
    ├── daily_yield_trend.png
    ├── yield_by_station.png
    ├── yield_station_shift_heatmap.png
    ├── defect_pareto.png
    ├── control_chart.png
    ├── downtime_by_station.png
    └── slitting_incident.png
```

## Author

**Tanveer Shahi** — Industrial Engineer, M.S. Industrial & Systems
Engineering (Data Analytics), Wichita State University. Manufacturing
process engineering and data analytics: Python, SQL, Power BI, MES,
Lean Six Sigma / DMAIC, FMEA, SPC.

- GitHub: https://github.com/tanveer.shahii
