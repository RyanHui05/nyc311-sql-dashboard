-- a16: survival-based summary vs the usual closed-only summary, by income quintile (all categories).
--   km_median_hours        first hour at which the Kaplan-Meier share still open drops to <= 50%
--   closed_only_median     the median over closed requests only (what most dashboards report)
--   pct_open_after_7d/30d  Kaplan-Meier share still open at 168 h and 720 h
--   pct_censored           requests still open at the snapshot (dropped entirely by closed-only stats)
WITH km AS (
    SELECT income_quintile,
           min(hours) FILTER (WHERE share_still_open <= 0.5)                 AS km_median_hours,
           max(share_still_open) FILTER (WHERE hours = 24)                   AS s24,
           max(share_still_open) FILTER (WHERE hours = 168)                  AS s168,
           max(share_still_open) FILTER (WHERE hours = 720)                  AS s720,
           max(n_total)                                                       AS n_total,
           max(n_censored)                                                    AS n_censored
    FROM mv_km_curve
    WHERE category = 'All'
    GROUP BY income_quintile
),
closed_only AS (
    SELECT z.income_quintile,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY f.hours_to_close) AS closed_only_median
    FROM fct_requests f JOIN dim_zip z USING (zip)
    WHERE f.created_year IN (2023, 2024) AND z.income_quintile IS NOT NULL
      AND f.closure_class IN ('valid', 'instant')
    GROUP BY 1
)
SELECT k.income_quintile, k.n_total AS requests,
       round(100.0 * k.n_censored / k.n_total, 2)          AS pct_censored,
       k.km_median_hours,
       round(c.closed_only_median::numeric, 1)             AS closed_only_median_hours,
       round(100 * k.s24::numeric, 1)                      AS pct_open_after_24h,
       round(100 * k.s168::numeric, 1)                     AS pct_open_after_7d,
       round(100 * k.s720::numeric, 1)                     AS pct_open_after_30d
FROM km k JOIN closed_only c USING (income_quintile)
ORDER BY k.income_quintile;
