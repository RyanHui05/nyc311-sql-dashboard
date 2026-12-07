-- a13: requests per 1,000 residents by borough, category and year (join to borough population).
SELECT f.created_year AS year, b.borough_name AS borough, f.category, count(*) AS requests,
       round(1000.0 * count(*) / b.population_2020, 1) AS per_1000_residents,
       rank() OVER (PARTITION BY f.created_year, f.category ORDER BY count(*)::numeric / b.population_2020 DESC) AS rank_among_boroughs
FROM fct_requests f
JOIN dim_borough b ON b.borough = f.borough
GROUP BY f.created_year, b.borough_name, b.population_2020, f.category
ORDER BY year, category, rank_among_boroughs;
