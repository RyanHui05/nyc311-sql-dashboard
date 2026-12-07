-- a06: time to close by agency and year (agencies with 5,000+ requests in the year),
-- with the change in median hours from the previous year (LAG over each agency).
WITH a AS (
    SELECT agency, created_year AS year, count(*) AS requests,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY hours_to_close) AS median_hours,
           percentile_cont(0.9) WITHIN GROUP (ORDER BY hours_to_close) AS p90_hours,
           100.0 * count(*) FILTER (WHERE hours_to_close <= 168) / NULLIF(count(hours_to_close), 0) AS pct_closed_7d,
           100.0 * avg((closure_class = 'instant')::int) AS pct_instant
    FROM fct_requests
    GROUP BY 1, 2
    HAVING count(*) >= 5000
)
SELECT agency, year, requests,
       round(median_hours::numeric, 1)  AS median_hours,
       round(p90_hours::numeric, 1)     AS p90_hours,
       round(pct_closed_7d::numeric, 1) AS pct_closed_7d,
       round(pct_instant::numeric, 1)   AS pct_instant_close,
       round((median_hours - lag(median_hours) OVER (PARTITION BY agency ORDER BY year))::numeric, 1) AS median_change_vs_prev_year
FROM a
ORDER BY year DESC, median_hours DESC;
