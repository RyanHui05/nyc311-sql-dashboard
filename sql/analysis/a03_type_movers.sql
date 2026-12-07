-- a03: complaint types with the largest absolute change from 2023 to 2024 (types with 1,000+ requests in either year).
-- Conditional aggregation pivots the years; RANK() orders risers and fallers separately.
WITH p AS (
    SELECT agency, complaint_type, category,
           count(*) FILTER (WHERE created_year = 2023) AS n_2023,
           count(*) FILTER (WHERE created_year = 2024) AS n_2024
    FROM fct_requests
    GROUP BY 1, 2, 3
    HAVING greatest(count(*) FILTER (WHERE created_year = 2023), count(*) FILTER (WHERE created_year = 2024)) >= 1000
),
r AS (
    SELECT *, n_2024 - n_2023 AS change,
           rank() OVER (ORDER BY n_2024 - n_2023 DESC) AS riser_rank,
           rank() OVER (ORDER BY n_2024 - n_2023 ASC)  AS faller_rank
    FROM p
)
SELECT CASE WHEN riser_rank <= 10 THEN 'riser' ELSE 'faller' END AS direction,
       least(riser_rank, faller_rank) AS rank, agency, complaint_type, category, n_2023, n_2024, change,
       round(100.0 * change / NULLIF(n_2023, 0), 1) AS pct_change
FROM r
WHERE riser_rank <= 10 OR faller_rank <= 10
ORDER BY direction DESC, rank;
