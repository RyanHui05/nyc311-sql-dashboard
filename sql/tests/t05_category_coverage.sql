-- name: the category mapping covers the data: 'Other' holds under 2% of requests
SELECT round(100.0 * avg((category = 'Other')::int), 2) AS pct_other
FROM fct_requests
HAVING avg((category = 'Other')::int) >= 0.02;
