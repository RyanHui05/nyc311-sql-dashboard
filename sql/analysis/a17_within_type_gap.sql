-- a17: the income gap WITHIN each complaint type (2023-2024).
-- For every complaint type with 300+ requests in both the lowest (Q1) and highest (Q5) income quintile,
-- compare the share of requests closed within 7 days, counting still-open requests as NOT closed
-- (no survivorship bias). A 95% Wald interval on the difference (Q1 - Q5) flags which gaps are
-- larger than sampling noise; a gap is only called when the interval excludes 0 AND the gap is at
-- least 1 percentage point (with 100,000-row types, tiny differences are 'significant' but trivial).
-- Negative = lower-income ZIPs closed less often within 7 days. No multiple-comparison correction:
-- read the verdict column as a screen, not as 40 confirmed findings.
-- Note: these are associations by area, not evidence about how any single request was handled.
WITH base AS (
    SELECT z.income_quintile AS q, f.agency, f.complaint_type, f.category,
           (f.closed_at IS NOT NULL AND f.hours_to_close <= 168)::int AS closed_7d,
           f.hours_to_close
    FROM fct_requests f JOIN dim_zip z USING (zip)
    WHERE f.created_year IN (2023, 2024) AND z.income_quintile IN (1, 5)
      AND f.closure_class <> 'closed_before_open'
),
by_type AS (
    SELECT agency, complaint_type, category,
           count(*) FILTER (WHERE q = 1)                                  AS n_q1,
           count(*) FILTER (WHERE q = 5)                                  AS n_q5,
           avg(closed_7d) FILTER (WHERE q = 1)                            AS p_q1,
           avg(closed_7d) FILTER (WHERE q = 5)                            AS p_q5,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY hours_to_close) FILTER (WHERE q = 1) AS med_closed_q1,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY hours_to_close) FILTER (WHERE q = 5) AS med_closed_q5
    FROM base
    GROUP BY 1, 2, 3
),
gaps AS (
    SELECT *, p_q1 - p_q5 AS diff,
           1.96 * sqrt(p_q1 * (1 - p_q1) / n_q1 + p_q5 * (1 - p_q5) / n_q5) AS half_width
    FROM by_type
    WHERE n_q1 >= 300 AND n_q5 >= 300
)
SELECT agency, complaint_type, category, n_q1, n_q5,
       round(100 * p_q1::numeric, 1)                         AS pct_closed_7d_q1,
       round(100 * p_q5::numeric, 1)                         AS pct_closed_7d_q5,
       round(100 * diff::numeric, 1)                         AS gap_pp,
       round(100 * (diff - half_width)::numeric, 1)          AS gap_ci_low,
       round(100 * (diff + half_width)::numeric, 1)          AS gap_ci_high,
       CASE WHEN diff - half_width > 0 AND diff >= 0.01  THEN 'Q1 faster'   -- CI excludes 0 AND gap >= 1 pp
            WHEN diff + half_width < 0 AND diff <= -0.01 THEN 'Q1 slower'
            ELSE 'no clear gap' END                          AS verdict,
       round(med_closed_q1::numeric, 1)                      AS median_hours_closed_q1,
       round(med_closed_q5::numeric, 1)                      AS median_hours_closed_q5,
       rank() OVER (ORDER BY n_q1 + n_q5 DESC)               AS volume_rank
FROM gaps
ORDER BY n_q1 + n_q5 DESC;
