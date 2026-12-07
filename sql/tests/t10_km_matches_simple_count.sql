-- name: Kaplan-Meier at 7 days equals the plain share not closed within 168 h (no request is censored that early)
-- Every still-open 2023-2024 request was observed for far longer than 7 days at the snapshot, so before 168 h
-- the curve has no censoring and the product-limit estimate must equal a simple count. This checks the
-- window-function arithmetic in sql/02_km_view.sql against an independent calculation.
WITH simple AS (
    SELECT z.income_quintile,
           1 - avg((f.closure_class IN ('valid', 'instant') AND ceil(f.hours_to_close) <= 168)::int) AS share_open_168
    FROM fct_requests f JOIN dim_zip z USING (zip)
    WHERE f.created_year IN (2023, 2024) AND z.income_quintile IS NOT NULL
      AND f.closure_class <> 'closed_before_open'
    GROUP BY 1
),
early_censoring AS (
    SELECT count(*) AS n FROM fct_requests f
    WHERE f.created_year IN (2023, 2024) AND f.closure_class = 'open'
      AND f.created_at > (SELECT max(closed_at) FROM fct_requests WHERE closed_at <= now()) - interval '168 hours'
)
SELECT k.income_quintile, k.share_still_open AS km, s.share_open_168 AS simple, (SELECT n FROM early_censoring) AS early_censored
FROM mv_km_curve k JOIN simple s USING (income_quintile)
WHERE k.category = 'All' AND k.hours = 168
  AND ((SELECT n FROM early_censoring) > 0 OR abs(k.share_still_open - s.share_open_168) > 1e-9);
