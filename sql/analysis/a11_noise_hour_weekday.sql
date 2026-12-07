-- a11: when noise complaints are filed (2024), by weekday and hour.
-- Requests time-stamped exactly 00:00:00 are excluded: they are date-only records, not midnight calls.
SELECT extract(isodow FROM created_at)::int AS iso_dow, trim(to_char(created_at, 'Day')) AS weekday,
       extract(hour FROM created_at)::int AS hour, count(*) AS requests
FROM fct_requests
WHERE category = 'Noise' AND created_year = 2024 AND NOT created_at_midnight
GROUP BY 1, 2, 3
ORDER BY 1, 3;
