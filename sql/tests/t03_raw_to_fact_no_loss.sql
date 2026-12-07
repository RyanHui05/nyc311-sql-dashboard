-- name: no rows lost or duplicated between raw_311 and fct_requests
SELECT (SELECT count(*) FROM raw_311)                    AS raw_rows,
       (SELECT count(DISTINCT unique_key) FROM raw_311)  AS raw_distinct_keys,
       (SELECT count(*) FROM fct_requests)               AS fact_rows
WHERE (SELECT count(*) FROM raw_311) <> (SELECT count(*) FROM fct_requests)
   OR (SELECT count(*) FROM raw_311) <> (SELECT count(DISTINCT unique_key) FROM raw_311);
