-- =====================================================================================
-- 01_models.sql : build the analysis-ready star schema from the raw text tables.
--
--   fct_requests         one row per 311 service request (typed, cleaned, flagged)
--   dim_complaint_type   (agency, complaint type) -> analysis category
--   dim_borough          borough population (NYC DCP, 2020)
--   dim_zip              NYC ZIP -> ACS 2018-22 population, median household income, income quintile
--   dim_date             calendar
--
-- Design notes
--   * Complaint types are case-normalised: HPD writes 'ELEVATOR', DOB writes 'Elevator'.
--   * Closure quality is classified instead of silently dropped (closure_class):
--       open                 no closed date
--       closed_before_open   closed date earlier than created date (data error)
--       instant              closed < 60 seconds after creation (mostly administrative closures / referrals)
--       valid                everything else
--     Time-to-close metrics use closure_class IN ('valid','instant') by default; README discusses the
--     sensitivity of excluding 'instant'.
--   * ZIP is kept only if it is a 5-digit code; ZCTA (census) ~ ZIP is an approximation.
-- =====================================================================================

-- ---------- complaint type -> category ------------------------------------------------
DROP TABLE IF EXISTS dim_complaint_type CASCADE;
CREATE TABLE dim_complaint_type AS
WITH types AS (
    SELECT agency, initcap(lower(trim(complaint_type))) AS complaint_type, count(*) AS n_raw
    FROM raw_311
    GROUP BY 1, 2
)
SELECT
    row_number() OVER (ORDER BY agency, complaint_type) AS complaint_type_id,
    agency,
    complaint_type,
    CASE
        WHEN complaint_type ILIKE 'noise%'                                          THEN 'Noise'
        WHEN complaint_type = 'Heat/Hot Water'                                      THEN 'Heat & hot water'
        WHEN agency = 'HPD'                                                         THEN 'Housing conditions'
        WHEN agency = 'TLC'
          OR complaint_type IN ('Illegal Parking', 'Blocked Driveway', 'Abandoned Vehicle', 'Derelict Vehicles',
                                'Abandoned Bike', 'Broken Parking Meter', 'Municipal Parking Facility',
                                'Bike/Roller/Skate Chronic', 'E-Scooter', 'Traffic')       THEN 'Vehicles & parking'
        WHEN agency = 'DOT'
          OR (agency = 'DEP' AND (complaint_type ILIKE '%water%' OR complaint_type ILIKE '%sewer%'
                                  OR complaint_type IN ('Green Infrastructure', 'Plant')))  THEN 'Streets & infrastructure'
        WHEN agency IN ('DSNY', 'DEP')                                              THEN 'Sanitation & environment'
        WHEN agency = 'DOB'                                                         THEN 'Buildings & construction'
        WHEN agency = 'DOHMH'                                                       THEN 'Health & food safety'
        WHEN agency = 'DPR'                                                         THEN 'Parks & trees'
        WHEN agency IN ('NYPD', 'DHS')                                              THEN 'Public safety & homelessness'
        ELSE 'Other'
    END AS category,
    n_raw
FROM types;
CREATE UNIQUE INDEX ON dim_complaint_type (agency, complaint_type);

-- ---------- borough -------------------------------------------------------------------
DROP TABLE IF EXISTS dim_borough CASCADE;
CREATE TABLE dim_borough AS
SELECT borough, initcap(lower(borough)) AS borough_name, population_2020
FROM raw_borough_population;
ALTER TABLE dim_borough ADD PRIMARY KEY (borough);

-- ---------- facts ---------------------------------------------------------------------
DROP TABLE IF EXISTS fct_requests CASCADE;
CREATE TABLE fct_requests AS
WITH typed AS (
    SELECT
        r.unique_key::bigint                                        AS request_id,
        r.created_date::timestamp                                   AS created_at,
        NULLIF(r.closed_date, '')::timestamp                        AS closed_at,
        r.agency,
        initcap(lower(trim(r.complaint_type)))                      AS complaint_type,
        NULLIF(trim(r.descriptor), '')                              AS descriptor,
        NULLIF(trim(r.location_type), '')                           AS location_type,
        CASE WHEN r.incident_zip ~ '^[0-9]{5}$' THEN r.incident_zip END AS zip,
        NULLIF(upper(trim(r.borough)), 'UNSPECIFIED')               AS borough,
        upper(coalesce(NULLIF(r.open_data_channel_type, ''), 'UNKNOWN')) AS channel,
        r.status,
        NULLIF(r.community_board, '')                               AS community_board,
        NULLIF(r.latitude, '')::double precision                    AS latitude,
        NULLIF(r.longitude, '')::double precision                   AS longitude
    FROM raw_311 r
)
SELECT
    t.request_id,
    t.created_at,
    t.closed_at,
    t.created_at::date                                              AS created_date,
    extract(year FROM t.created_at)::int                            AS created_year,
    t.agency,
    ct.complaint_type_id,
    t.complaint_type,
    ct.category,
    t.descriptor,
    t.location_type,
    t.zip,
    t.borough,
    t.channel,
    t.status,
    t.community_board,
    t.latitude,
    t.longitude,
    (t.created_at::time = time '00:00:00')                          AS created_at_midnight,
    CASE
        WHEN t.closed_at IS NULL                                    THEN 'open'
        WHEN t.closed_at < t.created_at                             THEN 'closed_before_open'
        WHEN t.closed_at - t.created_at < interval '60 seconds'     THEN 'instant'
        ELSE 'valid'
    END                                                             AS closure_class,
    CASE WHEN t.closed_at >= t.created_at
         THEN extract(epoch FROM t.closed_at - t.created_at) / 3600.0 END AS hours_to_close
FROM typed t
JOIN dim_complaint_type ct ON ct.agency = t.agency AND ct.complaint_type = t.complaint_type;

ALTER TABLE fct_requests ADD PRIMARY KEY (request_id);
CREATE INDEX ON fct_requests (created_date);
CREATE INDEX ON fct_requests (category, created_date);
CREATE INDEX ON fct_requests (borough);
CREATE INDEX ON fct_requests (zip);
CREATE INDEX ON fct_requests (agency);

-- ---------- ZIP (census) ----------------------------------------------------------------
-- NYC ZIPs = 5-digit ZIPs with 100+ requests whose most common borough is known.
-- Income quintiles are POPULATION-weighted: each quintile holds ~20% of residents, not 20% of ZIPs.
DROP TABLE IF EXISTS dim_zip CASCADE;
CREATE TABLE dim_zip AS
WITH zip_borough AS (
    SELECT zip, borough, count(*) AS n,
           row_number() OVER (PARTITION BY zip ORDER BY count(*) DESC) AS rn,
           sum(count(*)) OVER (PARTITION BY zip) AS zip_total
    FROM fct_requests
    WHERE zip IS NOT NULL AND borough IS NOT NULL
    GROUP BY zip, borough
),
acs AS (
    SELECT zcta,
           NULLIF(population, '')::int AS population,
           CASE WHEN median_household_income::bigint > 0 THEN median_household_income::int END AS median_household_income
    FROM raw_acs_zcta
),
nyc AS (
    SELECT zb.zip, zb.borough, zb.zip_total AS requests_all_years, a.population, a.median_household_income
    FROM zip_borough zb
    JOIN acs a ON a.zcta = zb.zip
    WHERE zb.rn = 1 AND zb.zip_total >= 100
),
ranked AS (
    SELECT *,
           sum(population) FILTER (WHERE median_household_income IS NOT NULL AND population >= 500)
               OVER (ORDER BY median_household_income, zip ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_pop,
           sum(population) FILTER (WHERE median_household_income IS NOT NULL AND population >= 500) OVER () AS tot_pop
    FROM nyc
)
SELECT zip, borough, requests_all_years, population, median_household_income,
       CASE WHEN median_household_income IS NOT NULL AND population >= 500
            THEN least(5, ceil(5.0 * cum_pop / tot_pop))::int END AS income_quintile
FROM ranked;
ALTER TABLE dim_zip ADD PRIMARY KEY (zip);

-- ---------- calendar ---------------------------------------------------------------------
DROP TABLE IF EXISTS dim_date CASCADE;
CREATE TABLE dim_date AS
SELECT d::date AS date,
       extract(year FROM d)::int       AS year,
       extract(month FROM d)::int      AS month,
       to_char(d, 'Mon')               AS month_name,
       extract(isodow FROM d)::int     AS iso_dow,
       trim(to_char(d, 'Day'))         AS day_name,
       extract(isodow FROM d) >= 6     AS is_weekend
FROM generate_series((SELECT min(created_date) FROM fct_requests),
                     (SELECT max(created_date) FROM fct_requests), interval '1 day') AS d;
ALTER TABLE dim_date ADD PRIMARY KEY (date);

ANALYZE fct_requests; ANALYZE dim_zip; ANALYZE dim_complaint_type; ANALYZE dim_date; ANALYZE dim_borough;
