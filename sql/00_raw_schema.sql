-- Raw landing tables. Everything is loaded as text exactly as downloaded; typing and cleaning
-- happen in 01_models.sql so that bad values are counted (see tests/) instead of crashing the load.
DROP TABLE IF EXISTS raw_311 CASCADE;
CREATE TABLE raw_311 (
    unique_key                      text,
    created_date                    text,
    closed_date                     text,
    agency                          text,
    agency_name                     text,
    complaint_type                  text,
    descriptor                      text,
    location_type                   text,
    incident_zip                    text,
    status                          text,
    borough                         text,
    open_data_channel_type          text,
    community_board                 text,
    council_district                text,
    resolution_action_updated_date  text,
    latitude                        text,
    longitude                       text
);

DROP TABLE IF EXISTS raw_borough_population CASCADE;
CREATE TABLE raw_borough_population (borough text, population_2020 integer);

-- row counts the API reported for each weekly download window (used by tests/t01_completeness.sql)
DROP TABLE IF EXISTS raw_download_counts CASCADE;
CREATE TABLE raw_download_counts (week_start date, api_count integer, file_lines integer);

DROP TABLE IF EXISTS raw_acs_zcta CASCADE;
CREATE TABLE raw_acs_zcta (zcta text, population text, median_household_income text);
