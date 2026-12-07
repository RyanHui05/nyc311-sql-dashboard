-- a09: are requests from lower-income ZIPs closed more slowly? (2023-2024)
-- A raw comparison is misleading because neighbourhoods file different kinds of complaints
-- (e.g. heat complaints are slow and concentrated in lower-income ZIPs). So the share closed
-- within 24 hours, 7 days and 30 days is DIRECTLY STANDARDISED: each quintile's per-complaint-type
-- rates are re-weighted to the same citywide complaint-type mix. Types are included only if every
-- quintile has 30+ requests of that type.
-- Still-open requests count as NOT closed (they stay in the denominator), so the rates have no
-- survivorship bias. The median is over closed requests only and is labelled so.
WITH base AS (
    SELECT z.income_quintile AS q, f.complaint_type_id, f.hours_to_close,
           (f.closed_at IS NOT NULL AND f.hours_to_close <= 24)::int  AS closed_24h,
           (f.closed_at IS NOT NULL AND f.hours_to_close <= 168)::int AS closed_7d,
           (f.closed_at IS NOT NULL AND f.hours_to_close <= 720)::int AS closed_30d
    FROM fct_requests f JOIN dim_zip z USING (zip)
    WHERE f.created_year IN (2023, 2024) AND z.income_quintile IS NOT NULL
      AND f.closure_class <> 'closed_before_open'
),
cell AS (
    SELECT q, complaint_type_id, count(*) AS n,
           avg(closed_24h) AS r24, avg(closed_7d) AS r7, avg(closed_30d) AS r30
    FROM base GROUP BY 1, 2
),
eligible AS (
    SELECT complaint_type_id FROM cell GROUP BY 1 HAVING count(*) = 5 AND min(n) >= 30
),
std_w AS (                                   -- citywide mix of the eligible types
    SELECT complaint_type_id, sum(n)::numeric / sum(sum(n)) OVER () AS w
    FROM cell WHERE complaint_type_id IN (SELECT complaint_type_id FROM eligible)
    GROUP BY 1
),
raw_q AS (
    SELECT q, count(*) AS requests,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY hours_to_close) AS median_hours,
           100.0 * avg(closed_24h) AS raw24, 100.0 * avg(closed_7d) AS raw7, 100.0 * avg(closed_30d) AS raw30
    FROM base GROUP BY 1
),
std_q AS (
    SELECT c.q, 100.0 * sum(s.w * c.r24) AS std24, 100.0 * sum(s.w * c.r7) AS std7, 100.0 * sum(s.w * c.r30) AS std30
    FROM cell c JOIN std_w s USING (complaint_type_id)
    GROUP BY 1
)
SELECT r.q AS income_quintile, r.requests, round(r.median_hours::numeric, 1) AS closed_only_median_hours,
       round(r.raw24::numeric, 1) AS raw_pct_closed_24h,  round(s.std24::numeric, 1) AS mix_adjusted_pct_closed_24h,
       round(r.raw7::numeric, 1)  AS raw_pct_closed_7d,   round(s.std7::numeric, 1)  AS mix_adjusted_pct_closed_7d,
       round(r.raw30::numeric, 1) AS raw_pct_closed_30d,  round(s.std30::numeric, 1) AS mix_adjusted_pct_closed_30d,
       (SELECT count(*) FROM eligible) AS types_in_standard,
       round(100.0 * (SELECT sum(n) FROM cell WHERE complaint_type_id IN (SELECT complaint_type_id FROM eligible))
             / (SELECT sum(n) FROM cell), 1) AS pct_of_requests_covered
FROM raw_q r JOIN std_q s USING (q)
ORDER BY r.q;
