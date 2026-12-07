-- a15: Kaplan-Meier curve of the share of requests still open, by income quintile and category
-- (from mv_km_curve, see sql/02_km_view.sql). Hourly for two days, then every 6 hours to 30 days.
SELECT income_quintile, category, hours, n_at_risk, closed_in_hour,
       round(share_still_open::numeric, 5) AS share_still_open
FROM mv_km_curve
WHERE hours <= 720 AND (hours <= 48 OR hours % 6 = 0)
ORDER BY category, income_quintile, hours;
