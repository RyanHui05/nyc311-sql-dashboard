-- a04: unusual days. Each day is compared with the SAME weekday in the previous 8 weeks
-- (weekly seasonality is strong), using a robust z-score: (n - median) / (1.4826 * MAD).
-- Postgres cannot use percentile_cont as a window function, so the rolling median and MAD are
-- computed with LATERAL subqueries. For each flagged day, the complaint type with the largest
-- excess over its own baseline explains the spike.
WITH daily AS (
    SELECT created_date AS d, count(*) AS n FROM fct_requests GROUP BY 1
),
scored AS (
    SELECT x.d, x.n, m.med, m.k, s.mad,
           (x.n - m.med) / NULLIF(1.4826 * s.mad, 0) AS robust_z
    FROM daily x
    CROSS JOIN LATERAL (
        SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY p.n) AS med, count(*) AS k
        FROM daily p
        WHERE p.d < x.d AND p.d >= x.d - 56 AND extract(isodow FROM p.d) = extract(isodow FROM x.d)
    ) m
    CROSS JOIN LATERAL (
        SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY abs(p.n - m.med)) AS mad
        FROM daily p
        WHERE p.d < x.d AND p.d >= x.d - 56 AND extract(isodow FROM p.d) = extract(isodow FROM x.d)
    ) s
    WHERE m.k = 8                                  -- need a full 8-week baseline
),
flagged AS (
    SELECT * FROM scored WHERE abs(robust_z) >= 4
),
type_day AS (
    SELECT f.d, t.complaint_type,
           count(*) FILTER (WHERE t.created_date = f.d)                    AS n_that_day,
           count(*) FILTER (WHERE t.created_date <> f.d) / 8.0             AS avg_same_weekday_before
    FROM flagged f
    JOIN fct_requests t
      ON t.created_date = f.d
      OR (t.created_date < f.d AND t.created_date >= f.d - 56 AND extract(isodow FROM t.created_date) = extract(isodow FROM f.d))
    GROUP BY f.d, t.complaint_type
),
driver AS (
    SELECT DISTINCT ON (d) d, complaint_type, n_that_day, round(avg_same_weekday_before, 0) AS baseline
    FROM type_day
    ORDER BY d, (n_that_day - avg_same_weekday_before) * sign((SELECT robust_z FROM flagged f WHERE f.d = type_day.d)) DESC
)
SELECT f.d AS day, to_char(f.d, 'Dy') AS weekday, f.n AS requests, round(f.med::numeric, 0) AS baseline_median,
       round(f.robust_z::numeric, 1) AS robust_z,
       dr.complaint_type AS main_driver, dr.n_that_day AS driver_requests, dr.baseline AS driver_baseline
FROM flagged f
JOIN driver dr ON dr.d = f.d
ORDER BY abs(f.robust_z) DESC;
