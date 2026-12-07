-- name: hours_to_close is set exactly when the closure is usable, and is never negative
SELECT closure_class, count(*) AS bad_rows
FROM fct_requests
WHERE (closure_class IN ('valid', 'instant') AND (hours_to_close IS NULL OR hours_to_close < 0))
   OR (closure_class IN ('open', 'closed_before_open') AND hours_to_close IS NOT NULL)
   OR (closure_class = 'instant' AND hours_to_close >= 60.0 / 3600)
GROUP BY closure_class;
