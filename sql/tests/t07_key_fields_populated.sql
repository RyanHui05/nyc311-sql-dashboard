-- name: key fields are mostly populated (borough missing < 1%, ZIP missing < 3%, created_at never missing)
SELECT round(100.0 * avg((borough IS NULL)::int), 2)    AS pct_no_borough,
       round(100.0 * avg((zip IS NULL)::int), 2)        AS pct_no_zip,
       count(*) FILTER (WHERE created_at IS NULL)       AS no_created_at
FROM fct_requests
HAVING avg((borough IS NULL)::int) >= 0.01
    OR avg((zip IS NULL)::int) >= 0.03
    OR count(*) FILTER (WHERE created_at IS NULL) > 0;
