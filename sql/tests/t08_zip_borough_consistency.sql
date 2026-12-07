-- name: a request's ZIP and borough agree for at least 98% of requests that have both
-- (dim_zip assigns each ZIP its most common borough; a few ZIPs genuinely straddle boroughs)
SELECT round(100.0 * avg((f.borough = z.borough)::int), 2) AS pct_agree
FROM fct_requests f
JOIN dim_zip z USING (zip)
WHERE f.borough IS NOT NULL
HAVING avg((f.borough = z.borough)::int) < 0.98;
