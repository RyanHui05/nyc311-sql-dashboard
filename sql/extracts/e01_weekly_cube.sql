-- e01: weekly cube for the dashboard and BI rebuilds: one row per (ISO week, borough, category).
-- Week = Monday-start ISO week of the creation date; the year column is the creation year, so a
-- week that spans New Year is split into two rows (one per year) and filters by year stay exact.
-- Closure counts treat still-open requests as not closed (no survivorship bias).
SELECT f.created_year                                         AS year,
       date_trunc('week', f.created_date)::date               AS week_start,
       coalesce(f.borough, 'UNSPECIFIED')                     AS borough,
       f.category,
       count(*)                                               AS requests,
       count(*) FILTER (WHERE f.closure_class IN ('valid', 'instant') AND f.hours_to_close <= 24)  AS closed_24h,
       count(*) FILTER (WHERE f.closure_class IN ('valid', 'instant') AND f.hours_to_close <= 168) AS closed_7d,
       count(*) FILTER (WHERE f.closure_class = 'open')       AS still_open,
       count(*) FILTER (WHERE f.closure_class = 'closed_before_open') AS bad_close_dates
FROM fct_requests f
WHERE f.created_year IN (2023, 2024)
GROUP BY 1, 2, 3, 4
ORDER BY 1, 2, 3, 4;
