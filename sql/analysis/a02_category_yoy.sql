-- a02: requests by category, 2023 vs 2024, with growth and each category's share (window over the year).
WITH c AS (
    SELECT category, created_year AS year, count(*) AS n
    FROM fct_requests GROUP BY 1, 2
),
w AS (
    SELECT category, year, n,
           100.0 * n / sum(n) OVER (PARTITION BY year)               AS pct_of_year,
           lag(n) OVER (PARTITION BY category ORDER BY year)          AS prev_n
    FROM c
)
SELECT category, year, n AS requests, round(pct_of_year, 1) AS pct_of_year, prev_n AS requests_prev_year,
       round(100.0 * (n - prev_n) / prev_n, 1) AS pct_change_vs_prev_year
FROM w
ORDER BY year DESC, requests DESC;
