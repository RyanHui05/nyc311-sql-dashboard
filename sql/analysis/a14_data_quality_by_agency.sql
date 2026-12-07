-- a14: data quality by agency: how each agency's closures are classified (both years).
-- 'instant' closures (< 60 s) inflate fast-close metrics for agencies that close by referral.
SELECT agency, count(*) AS requests,
       round(100.0 * avg((closure_class = 'valid')::int), 1)               AS pct_valid,
       round(100.0 * avg((closure_class = 'instant')::int), 1)             AS pct_instant,
       round(100.0 * avg((closure_class = 'open')::int), 2)                AS pct_open,
       round(100.0 * avg((closure_class = 'closed_before_open')::int), 2)  AS pct_closed_before_open,
       round(100.0 * avg(created_at_midnight::int), 1)                     AS pct_midnight_timestamp,
       round(100.0 * avg((zip IS NULL)::int), 1)                           AS pct_missing_zip
FROM fct_requests
GROUP BY agency
HAVING count(*) >= 1000
ORDER BY pct_instant DESC;
