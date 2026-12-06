-- MES-style queries against the SQLite database (data/battery_yield.db).
-- Run all of them with:
--     sqlite3 data/battery_yield.db < sql/queries.sql
-- or one at a time from any SQLite client.
-- Date range in the data: 2026-09-01 to 2026-11-29 (90 days, synthetic).

-- 1. Daily overall yield (the number the daily control chart is built on)
SELECT
    date,
    SUM(units_produced) AS units,
    SUM(good_units) AS good_units,
    ROUND(100.0 * SUM(good_units) / SUM(units_produced), 2) AS yield_pct
FROM production
GROUP BY date
ORDER BY date;

-- 2. Yield by station, all 90 days
SELECT
    station,
    SUM(units_produced) AS units,
    ROUND(100.0 * SUM(good_units) / SUM(units_produced), 2) AS yield_pct,
    ROUND(100.0 * SUM(defective_units) / SUM(units_produced), 2) AS defect_pct
FROM production
GROUP BY station
ORDER BY yield_pct;

-- 3. Yield by station and shift (finds the worst station/shift cell)
SELECT
    station,
    shift,
    SUM(units_produced) AS units,
    ROUND(100.0 * SUM(good_units) / SUM(units_produced), 2) AS yield_pct
FROM production
GROUP BY station, shift
ORDER BY yield_pct;

-- 4. Top defect types overall (Pareto input)
SELECT
    defect_type,
    SUM(count) AS total_defects,
    ROUND(100.0 * SUM(count) /
        (SELECT SUM(count) FROM defects), 1) AS pct_of_defects
FROM defects
GROUP BY defect_type
ORDER BY total_defects DESC;

-- 5. Worst 10 station-shift-days by yield (min. 1,000 units, so a
--    small run can't dominate the list)
SELECT
    date,
    station,
    shift,
    units_produced,
    ROUND(100.0 * good_units / units_produced, 2) AS yield_pct,
    defective_units
FROM production
WHERE units_produced >= 1000
ORDER BY yield_pct
LIMIT 10;

-- 6. Downtime summary by station (hours), with the worst shift named
SELECT
    station,
    ROUND(SUM(downtime_min) / 60.0, 1) AS downtime_hours,
    ROUND(AVG(downtime_min), 1) AS avg_downtime_min_per_shift,
    ROUND(MAX(downtime_min), 1) AS max_downtime_min_single_shift
FROM production
GROUP BY station
ORDER BY downtime_hours DESC;

-- 7. Incident deep-dive: Slitting, Night shift — daily yield and
--    tab-misalignment counts, Oct 2026 (blade-replacement window)
SELECT
    p.date,
    ROUND(100.0 * p.good_units / p.units_produced, 2) AS slitting_night_yield_pct,
    p.defective_units,
    COALESCE(SUM(d.count), 0) AS tab_misalignment
FROM production p
LEFT JOIN defects d
    ON d.date = p.date
   AND d.station = p.station
   AND d.shift = p.shift
   AND d.defect_type = 'Tab misalignment'
WHERE p.station = 'Slitting'
  AND p.shift = 'C'
  AND p.date BETWEEN '2026-10-01' AND '2026-11-15'
GROUP BY p.date, p.good_units, p.units_produced, p.defective_units
ORDER BY p.date;
