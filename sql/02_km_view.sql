-- =====================================================================================
-- 02_km_view.sql : Kaplan-Meier time-to-close curves, stored as a materialized view.
--
-- Why: "median hours to close" over CLOSED requests drops every request that is still open,
-- so the slowest cases vanish from the denominator (survivorship bias). Here a still-open
-- request is right-censored at the data snapshot (the latest valid closed_at in the extract),
-- so it stays at risk for as long as it was observed.
--
-- S(t) = share of requests still open t hours after creation, per (income quintile, category),
-- plus category = 'All'. Requests created in 2023-2024 in ZIPs with an income quintile.
--   time bucket = ceil(hours to close), 0 for instant closures; anything past 30 days is lumped
--                 into bucket 721, which leaves S(t) for t <= 720 unchanged but keeps those
--                 requests in the risk set.
--   d(t) closures in bucket t, c(t) censored in bucket t, n(t) = N - closures/censorings before t
--   S(t) = prod_{u <= t} (1 - d(u)/n(u)), computed as exp(sum(ln(.))) with a window function.
-- Requests whose closed date is before their created date (data errors) are excluded.
-- Materialized because the curve is read by several queries and by the dashboard export.
-- =====================================================================================
DROP MATERIALIZED VIEW IF EXISTS mv_km_curve;
CREATE MATERIALIZED VIEW mv_km_curve AS
WITH snapshot AS (
    SELECT max(closed_at) AS ts FROM fct_requests WHERE closed_at <= now()
),
base AS (
    SELECT z.income_quintile AS q, f.category,
           CASE WHEN f.closed_at IS NOT NULL THEN 1 ELSE 0 END AS closed,
           least(721, greatest(0, ceil(
               CASE WHEN f.closed_at IS NOT NULL THEN f.hours_to_close
                    ELSE extract(epoch FROM (SELECT ts FROM snapshot) - f.created_at) / 3600.0 END)))::int AS t
    FROM fct_requests f JOIN dim_zip z USING (zip)
    WHERE f.created_year IN (2023, 2024) AND z.income_quintile IS NOT NULL
      AND f.closure_class <> 'closed_before_open'
),
counts AS (
    SELECT q, coalesce(category, 'All') AS category, t,
           sum(closed) AS d, sum(1 - closed) AS c
    FROM base
    GROUP BY GROUPING SETS ((q, category, t), (q, t))
),
grid AS (                                    -- every bucket 0..721 for every group: no gaps in the curve
    SELECT g.q, g.category, s.t
    FROM (SELECT DISTINCT q, category FROM counts) g CROSS JOIN generate_series(0, 721) AS s(t)
),
filled AS (
    SELECT g.q, g.category, g.t, coalesce(c.d, 0) AS d, coalesce(c.c, 0) AS c
    FROM grid g LEFT JOIN counts c USING (q, category, t)
),
at_risk AS (
    SELECT *,
           sum(d + c) OVER (PARTITION BY q, category)
             - coalesce(sum(d + c) OVER (PARTITION BY q, category ORDER BY t
                                         ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS n_at_risk,
           sum(d + c) OVER (PARTITION BY q, category) AS n_total,
           sum(c) OVER (PARTITION BY q, category) AS n_censored
    FROM filled
)
SELECT q AS income_quintile, category, t AS hours, n_total, n_censored, n_at_risk, d AS closed_in_hour,
       exp(sum(CASE WHEN n_at_risk > 0 THEN ln(greatest(1.0 - d::float8 / n_at_risk, 1e-12)) ELSE 0 END)
           OVER (PARTITION BY q, category ORDER BY t)) AS share_still_open
FROM at_risk;

CREATE UNIQUE INDEX ON mv_km_curve (category, income_quintile, hours);
ANALYZE mv_km_curve;
