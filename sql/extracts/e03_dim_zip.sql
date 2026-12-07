-- e03: ZIP dimension (census attributes) for the map tooltip and BI rebuilds.
SELECT zip, borough, population, median_household_income, income_quintile
FROM dim_zip
ORDER BY zip;
