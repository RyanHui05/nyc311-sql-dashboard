-- a01: headline service metrics by year.
-- Time-to-close uses usable closures (closure_class valid or instant); percentiles are ordered-set aggregates.
SELECT created_year                                                              AS year,
       count(*)                                                                  AS requests,
       round(100.0 * avg((closure_class IN ('valid', 'instant'))::int), 1)      AS pct_with_usable_close,
       round(100.0 * avg((closure_class = 'open')::int), 2)                     AS pct_still_open,
       round(100.0 * avg((closure_class = 'instant')::int), 1)                  AS pct_instant_close,
       round(100.0 * avg((closure_class = 'closed_before_open')::int), 2)       AS pct_closed_before_open,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY hours_to_close)::numeric, 1) AS median_hours,
       round(percentile_cont(0.9) WITHIN GROUP (ORDER BY hours_to_close)::numeric, 1) AS p90_hours,
       round(100.0 * count(*) FILTER (WHERE hours_to_close <= 24) / count(hours_to_close), 1)  AS pct_closed_1d,
       round(100.0 * count(*) FILTER (WHERE hours_to_close <= 168) / count(hours_to_close), 1) AS pct_closed_7d
FROM fct_requests
GROUP BY created_year
ORDER BY year;
