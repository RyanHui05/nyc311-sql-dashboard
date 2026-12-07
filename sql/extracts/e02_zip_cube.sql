-- e02: ZIP cube for the map: one row per (year, ZIP, category), with the ZIP's census attributes.
-- Only ZIPs in dim_zip (NYC ZIPs with 100+ requests, matched to an ACS ZCTA).
SELECT f.created_year                                         AS year,
       f.zip,
       z.borough                                              AS zip_borough,
       f.category,
       count(*)                                               AS requests,
       count(*) FILTER (WHERE f.closure_class IN ('valid', 'instant') AND f.hours_to_close <= 168) AS closed_7d,
       count(*) FILTER (WHERE f.closure_class = 'open')       AS still_open
FROM fct_requests f
JOIN dim_zip z USING (zip)
WHERE f.created_year IN (2023, 2024)
GROUP BY 1, 2, 3, 4
ORDER BY 1, 2, 4;
