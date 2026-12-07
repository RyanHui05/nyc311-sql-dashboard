-- name: population-weighted income quintiles each hold 15-25% of the residents of ranked ZIPs
WITH q AS (
    SELECT income_quintile, sum(population) AS pop FROM dim_zip WHERE income_quintile IS NOT NULL GROUP BY 1
)
SELECT income_quintile, round(100.0 * pop / sum(pop) OVER (), 1) AS pct_population
FROM q
WHERE NOT (pop::numeric / (SELECT sum(pop) FROM q) BETWEEN 0.15 AND 0.25)
   OR (SELECT count(*) FROM q) <> 5;
