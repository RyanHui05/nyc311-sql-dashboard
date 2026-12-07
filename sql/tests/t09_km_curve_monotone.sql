-- name: Kaplan-Meier share still open starts at or below 1, never rises, and the risk set never grows
SELECT category, income_quintile, hours, share_still_open, prev_share, n_at_risk, prev_at_risk
FROM (
    SELECT category, income_quintile, hours, share_still_open, n_at_risk,
           lag(share_still_open) OVER w AS prev_share,
           lag(n_at_risk)        OVER w AS prev_at_risk
    FROM mv_km_curve
    WINDOW w AS (PARTITION BY category, income_quintile ORDER BY hours)
) x
WHERE share_still_open > 1 + 1e-9 OR share_still_open < -1e-9
   OR share_still_open > prev_share + 1e-9
   OR n_at_risk > prev_at_risk;
