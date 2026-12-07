-- a05: open backlog at the end of each day = running total created - running total closed.
-- Only requests created from 2023-01-01 are in the data, so the backlog starts at 0 on that date
-- (a warm-up effect); the dashboard therefore shows 2024 only.
WITH created AS (
    SELECT created_date AS d, count(*) AS n_created FROM fct_requests GROUP BY 1
),
closed AS (
    SELECT closed_at::date AS d, count(*) AS n_closed
    FROM fct_requests
    WHERE closure_class IN ('valid', 'instant')
    GROUP BY 1
)
SELECT dd.date AS day,
       coalesce(c.n_created, 0) AS created,
       coalesce(x.n_closed, 0)  AS closed,
       sum(coalesce(c.n_created, 0) - coalesce(x.n_closed, 0)) OVER (ORDER BY dd.date) AS open_backlog
FROM dim_date dd
LEFT JOIN created c ON c.d = dd.date
LEFT JOIN closed  x ON x.d = dd.date
ORDER BY dd.date;
