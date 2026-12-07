# Rebuilding the dashboard in Tableau Public or Power BI

The HTML dashboard (`dashboard/index.html`) is self-contained and needs no software. If you also want a
Tableau Public or Power BI version (for a portfolio link, or to show the tool on a resume), everything it
needs is in `bi/`, written by `src/05_build_dashboard.py` straight from the SQL in `sql/extracts/`.

| File | Grain | Use it for |
|---|---|---|
| `bi/e01_weekly_cube.csv` | year × ISO week × borough × category | KPI tiles, weekly line, category bars |
| `bi/e02_zip_cube.csv` | year × ZIP × category | ZIP map, per-capita rates |
| `bi/e03_dim_zip.csv` | ZIP | population, median household income, income quintile |
| `bi/e04_dim_borough.csv` | borough | borough population (per-capita rates) |
| `outputs/a15_km_time_to_close.csv` | quintile × category × hour | survival curve |
| `outputs/a17_within_type_gap.csv` | complaint type | within-type gap dot plot |
| `outputs/a09_equity_resolution.csv` | quintile | raw vs mix-adjusted dumbbell |
| `outputs/a04_daily_anomalies.csv` | day | unusual-days table |

All closure counts treat still-open requests as **not closed**, so the rates match the HTML version.

For Tableau Public's in-browser editor, `bi/nyc311_tableau.xlsx` (from `src/07_tableau_workbook.py`) holds the same
tables in one file, pre-joined: borough population on the weekly sheet, ZIP population and income on the ZIP
sheet, and quintiles labelled "Q1 lowest income" to "Q5 highest income". With it, skip the relationships in step 1.

## Tableau Public (free)

Tableau Public needs a free account at public.tableau.com, and publishing makes the workbook public. Ryan should create the account and publish it himself.

1. **Connect.** Text file → `e01_weekly_cube.csv`. Add `e04_dim_borough.csv` as a *relationship* on `borough`.
   Add `e02_zip_cube.csv` as a second data source and relate it to `e03_dim_zip.csv` on `zip`.
2. **Calculated fields** (data source e01):
   - `Closed in 7 days %` = `SUM([closed_7d]) / SUM([requests])`
   - `Closed in 24 h %` = `SUM([closed_24h]) / SUM([requests])`
   - `Still open %` = `SUM([still_open]) / SUM([requests])`
   - `Per 1,000 a year` = `SUM([requests]) / SUM([population_2020]) * 1000 / COUNTD([year])`.
     With the relationship this stays at borough level. For the citywide figure use a FIXED LOD on population.
3. **Filters.** Put `year`, `borough` and `category` on the Filters shelf of one sheet, then *Apply to worksheets →
   All using this data source*. Show them as single-value dropdowns in one row across the top of the dashboard.
4. **Sheets.**
   - KPI tiles: four text sheets, one measure each.
   - Weekly line: `week_start` (exact date, continuous) on Columns, `SUM(requests)` on Rows.
   - Category bars: `category` on Rows, sorted by `SUM(requests)` descending.
   - Map: Tableau has no built-in NYC ZIP polygons that match MODZCTA. Either use the built-in **ZIP Code** geographic
     role on `zip` (filled map; close enough for a portfolio), or load the MODZCTA GeoJSON
     (`data/raw/modzcta.geojson`) as a spatial file and join on the `zcta` list (needs a split of that field).
   - Survival curve: `hours` on Columns, `share_still_open` on Rows, `income_quintile` on Color as a discrete
     ordered field, and a `category` filter set to "All" by default.
   - Gap dot plot: `complaint_type` on Rows, `gap_pp` as a circle, and a reference band or Gantt bar from
     `gap_ci_low` to `gap_ci_high` (Gantt with size = `gap_ci_high - gap_ci_low`).
5. **Colours.** Use one blue (`#257de0`) for single-measure charts. For income quintiles, use a sequential blue
   palette of five steps from light (Q1) to dark (Q5): `#84b9f3 #519ced #257de0 #1b64be #0e3d7e`. Avoid
   rainbow palettes and dual axes.
6. **Publish.** File → Save to Tableau Public. Add the "What this does not show" caveats as a text box.

## Power BI Desktop (free, Windows)

A finished version is already in `powerbi/` (`NYC311.pbix`, its PDF export, and the `NYC311.pbip` project written
by `src/08_powerbi_project.py`). The steps below are for building one by hand.

Publishing to the web from Power BI needs a work or school account, so share the `.pbix` file or the PDF export instead.

1. **Get data → Text/CSV** for the four `bi/` files and the three `outputs/` files.
2. **Model view.** Make these relationships, all single-direction from the dimension to the fact:
   - `e04_dim_borough[borough]` 1→* `e01_weekly_cube[borough]`
   - `e03_dim_zip[zip]` 1→* `e02_zip_cube[zip]` (set `zip` to Text in both tables so leading zeros survive)
3. **DAX measures** (table e01):
   ```DAX
   Requests        = SUM ( e01_weekly_cube[requests] )
   Closed 7d %     = DIVIDE ( SUM ( e01_weekly_cube[closed_7d] ), [Requests] )
   Closed 24h %    = DIVIDE ( SUM ( e01_weekly_cube[closed_24h] ), [Requests] )
   Still open %    = DIVIDE ( SUM ( e01_weekly_cube[still_open] ), [Requests] )
   Years selected  = DISTINCTCOUNT ( e01_weekly_cube[year] )
   Per 1,000 a yr  =
       VAR pop = CALCULATE ( SUM ( e04_dim_borough[population_2020] ),
                             TREATAS ( VALUES ( e01_weekly_cube[borough] ), e04_dim_borough[borough] ) )
       RETURN DIVIDE ( [Requests], pop ) * 1000 / [Years selected]
   ```
4. **Slicers.** Add year, borough and category slicers in one row at the top. Use *Edit interactions* to stop the
   category slicer from filtering the category bar chart, so it highlights a bar rather than leaving one.
5. **Visuals.**
   - Card visuals for the KPIs; a line chart for `week_start`; a bar chart for categories.
   - For the map, use a **Shape map** with `data/raw/modzcta.geojson` converted to TopoJSON (for example with
     mapshaper.org), or a filled map on `zip`.
   - For the survival curve, a line chart with `hours` on the X axis, `share_still_open` on the Y axis, and
     `income_quintile` as the legend.
   - For the gap chart, use an error-bar line on a scatter or line chart: Analytics pane → Error bars, upper
     `gap_ci_high`, lower `gap_ci_low`.
6. **Theme.** View → Themes → Customize: set the data colours to the blues above, the gridlines to `#e7e7e7`
   and the font to Segoe UI.

## Checking the rebuild

Compare three numbers with the HTML dashboard, with all filters cleared:
- total requests;
- share closed in 7 days;
- the Q1 and Q5 values on the survival curve at 168 hours.

If they differ, the usual cause is that still-open requests were dropped from a denominator.
