-- a08: who files requests? Requests per 1,000 residents by ZIP income quintile (2024),
-- overall and per category. Quintiles are population-weighted (see dim_zip).
WITH q AS (
    SELECT income_quintile, sum(population) AS residents,
           min(median_household_income) AS min_income, max(median_household_income) AS max_income
    FROM dim_zip WHERE income_quintile IS NOT NULL GROUP BY 1
),
r AS (
    SELECT z.income_quintile, f.category, count(*) AS n
    FROM fct_requests f JOIN dim_zip z USING (zip)
    WHERE f.created_year = 2024 AND z.income_quintile IS NOT NULL
    GROUP BY 1, 2
)
SELECT q.income_quintile, q.min_income, q.max_income, q.residents, coalesce(r.category, 'All categories') AS category,
       sum(r.n) AS requests,
       round(1000.0 * sum(r.n) / q.residents, 1) AS requests_per_1000_residents
FROM r JOIN q USING (income_quintile)
GROUP BY GROUPING SETS ((q.income_quintile, q.min_income, q.max_income, q.residents, r.category),
                        (q.income_quintile, q.min_income, q.max_income, q.residents))
ORDER BY category, income_quintile;
