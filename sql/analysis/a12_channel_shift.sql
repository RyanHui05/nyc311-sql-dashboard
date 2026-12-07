-- a12: how requests arrive (phone / online / mobile app / unknown) by year and borough.
SELECT created_year AS year, coalesce(borough, 'UNKNOWN') AS borough, channel, count(*) AS requests,
       round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY created_year, coalesce(borough, 'UNKNOWN')), 1) AS pct_within_year_borough
FROM fct_requests
GROUP BY 1, 2, 3
ORDER BY 1, 2, requests DESC;
