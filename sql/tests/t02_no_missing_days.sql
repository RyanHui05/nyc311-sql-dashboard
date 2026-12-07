-- name: every calendar day in the covered years has at least one request (no silent gaps in the download)
SELECT d.date
FROM dim_date d
LEFT JOIN (SELECT created_date, count(*) n FROM fct_requests GROUP BY 1) f ON f.created_date = d.date
WHERE f.n IS NULL;
