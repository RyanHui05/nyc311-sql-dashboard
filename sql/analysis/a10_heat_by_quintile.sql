-- a10: one complaint type, compared like-for-like: HPD heat/hot-water complaints in the 2024 heating seasons
-- (Jan-May and Oct-Dec) by income quintile. Volume per 1,000 residents and time to close.
WITH q AS (SELECT income_quintile, sum(population) AS residents FROM dim_zip WHERE income_quintile IS NOT NULL GROUP BY 1)
SELECT z.income_quintile,
       count(*) AS heat_requests,
       round(1000.0 * count(*) / q.residents, 1) AS per_1000_residents,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY f.hours_to_close)::numeric, 1) AS median_hours,
       round(percentile_cont(0.9) WITHIN GROUP (ORDER BY f.hours_to_close)::numeric, 1) AS p90_hours,
       round(100.0 * count(*) FILTER (WHERE f.hours_to_close <= 72) / NULLIF(count(f.hours_to_close), 0), 1) AS pct_closed_3d
FROM fct_requests f
JOIN dim_zip z USING (zip)
JOIN q ON q.income_quintile = z.income_quintile
WHERE f.created_year = 2024 AND f.complaint_type = 'Heat/Hot Water'
  AND extract(month FROM f.created_at) IN (1, 2, 3, 4, 5, 10, 11, 12)
GROUP BY z.income_quintile, q.residents
ORDER BY z.income_quintile;
