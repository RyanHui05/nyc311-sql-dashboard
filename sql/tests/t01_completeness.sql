-- name: every downloaded week has exactly as many rows in fct_requests as the API's count(*) for that window
-- (catches truncated downloads, rows lost in the join to dim_complaint_type, and duplicate loads)
WITH loaded AS (
    SELECT date_trunc('day', created_at)::date AS d, count(*) AS n FROM fct_requests GROUP BY 1
),
weeks AS (
    SELECT c.week_start, c.api_count,
           (SELECT coalesce(sum(n), 0) FROM loaded l
             WHERE l.d >= c.week_start AND l.d < least(c.week_start + 7, make_date(extract(year FROM c.week_start)::int + 1, 1, 1))) AS loaded_rows
    FROM raw_download_counts c
)
SELECT * FROM weeks WHERE loaded_rows <> api_count;
