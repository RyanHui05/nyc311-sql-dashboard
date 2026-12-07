-- a07: within each category, the three slowest complaint types (2024, 1,000+ usable closures),
-- and how each compares with its category's median.
WITH t AS (
    SELECT category, agency, complaint_type, count(hours_to_close) AS closed,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY hours_to_close) AS median_hours,
           100.0 * count(*) FILTER (WHERE hours_to_close <= 168) / NULLIF(count(hours_to_close), 0) AS pct_closed_7d
    FROM fct_requests
    WHERE created_year = 2024
    GROUP BY 1, 2, 3
    HAVING count(hours_to_close) >= 1000
),
c AS (
    SELECT category, percentile_cont(0.5) WITHIN GROUP (ORDER BY hours_to_close) AS cat_median
    FROM fct_requests WHERE created_year = 2024 GROUP BY 1
),
r AS (
    SELECT t.*, c.cat_median, row_number() OVER (PARTITION BY t.category ORDER BY t.median_hours DESC) AS rn
    FROM t JOIN c USING (category)
)
SELECT category, rn AS rank_in_category, agency, complaint_type, closed,
       round(median_hours::numeric, 1) AS median_hours, round(cat_median::numeric, 1) AS category_median_hours,
       round(pct_closed_7d::numeric, 1) AS pct_closed_7d
FROM r
WHERE rn <= 3
ORDER BY category, rn;
