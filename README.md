# NYC 311: how fast are requests closed, and is it the same in every neighbourhood?

**PostgreSQL · SQL (CTEs, window functions, LATERAL, GROUPING SETS, materialized view) · Python · HTML dashboard · Tableau · Power BI (DAX)**

**Live Tableau Public dashboard:** [NYC 311 Service Requests 2023-2024](https://public.tableau.com/app/profile/ryan.hui1274/viz/NYC311ServiceRequests2023-2024/NYC311dashboard)

![Dashboard](docs/dashboard_top.png)

## The question

New York's 311 line takes millions of non-emergency requests a year: noise, heat outages, potholes, illegal parking.
A common claim is that requests from poorer neighbourhoods are handled more slowly. This project asks:

1. Are requests from lower-income ZIP codes closed more slowly?
2. If so, is it how the city handles the *same* complaint, or the *kinds* of complaints that come in?

## Answer (2023-2024, 6,682,320 requests)

- **Raw, yes, in the first day.** Half of the requests from the lowest-income fifth of residents (by ZIP) were
  still open after **18 hours**, against **8 hours** in the highest-income fifth. Within 24 hours, 53.5% vs 58.0% were
  closed.
- **Adjusted for complaint mix, the gap disappears.** Give every income group the same citywide mix of complaint
  types (direct standardisation over 138 types covering 99.8% of requests) and the share closed within 24 hours is
  **58.5% vs 58.6%**. Across all five income groups the adjusted rate stays between 58.2% and 58.8%. The raw gap comes
  from *which* complaints are filed: for example, lower-income ZIPs file 3.9x as many heat and hot-water complaints
  per resident (54.3 vs 14.0 per 1,000), and those take longer to close than, say, a parking complaint.
- **The long tail runs the other way.** After 30 days, 14.9% of the highest-income fifth's requests were still
  open, against 9.1% of the lowest-income fifth's. The usual "median hours to close" hides this: it is computed on
  closed requests only, and high-income ZIPs have four times as many still open (3.24% vs 0.79%).
- **Complaint by complaint, there is no one-sided pattern.** Of the 104 complaint types with 300+ requests in both
  groups, 24 are closed less often within 7 days in lower-income ZIPs, 25 more often, and 55 show no gap of a point
  or more (95% intervals; a screen, not 104 confirmed findings).

**What this means:** whether a complaint gets closed quickly depends mostly on what it is about. A dashboard
that ranks neighbourhoods on raw closing speed would mislead. Comparing like with like (same complaint type, or a
standardised mix) is the fair test, and at that level this data shows no consistent income gap.

## What this does not show

- **311 counts measure reporting, not problems.** Some neighbourhoods are more likely to call.
- **"Closed" is not "fixed".** It means the agency closed the ticket; some close within seconds (referrals,
  "no violation observed"), and closure codes differ by agency. 34.4% of health department (DOHMH) requests close
  in under a minute.
- **Income is by area, not by person.** ZIP median household income from the Census ACS 2018-2022; nothing here is
  about who filed a request.
- **Associations, not causes.** Building age, agency workload and wording also differ by area; standardisation only
  removes differences in complaint type.

## Method

| Step | What | Where |
|---|---|---|
| 1. Download | Every 2023-2024 request from the NYC Open Data API in weekly windows; each window's row count is checked against the API's own `count(*)` | `src/01_download.py` |
| 2. Load | Bulk `COPY` into PostgreSQL raw tables (all text, nothing lost on load) | `src/02_load_pg.py`, `sql/00_raw_schema.sql` |
| 3. Model | Star schema: `fct_requests` (typed, cleaned, closure flagged), `dim_complaint_type` (type to category rules), `dim_zip` (Census income and population, **population-weighted** income quintiles), `dim_borough`, `dim_date` | `sql/01_models.sql` |
| 4. Test | 10 SQL data tests, each a query that returns the rows breaking a rule (0 rows = pass) | `sql/tests/`, `outputs/test_report.md` |
| 5. Analyse | 17 analysis queries | `sql/analysis/` |
| 6. Dashboard | Extracts to `bi/`, one self-contained HTML page (no internet needed) | `src/05_build_dashboard.py`, `dashboard/index.html` |
| 7. Performance | `EXPLAIN ANALYZE` timings, index check | `src/06_performance.py`, `docs/PERFORMANCE.md` |
| 8. BI tools | Tableau workbook data and the Power BI project | `src/07_tableau_workbook.py`, `src/08_powerbi_project.py`, `powerbi/` |

**Choices that matter for the answer:**

- **Still-open requests are kept.** Time to close is a **Kaplan-Meier survival curve** written in SQL
  (`sql/02_km_view.sql`): a request still open at the data snapshot is *censored*, not dropped. Test `t10` checks
  the window-function arithmetic against an independent count (they agree exactly at 168 hours).
- **Closure problems are flagged, not deleted.** Each request is `valid`, `instant` (closed in under 60 s),
  `open`, or `closed_before_open` (a data error: 0.13% in 2023, 0.03% in 2024).
- **Income quintiles hold equal numbers of residents** (each about 1.7 million), not equal numbers of ZIPs,
  which test `t06` checks.
- **Direct standardisation** (`a09`) re-weights each income group's per-type closure rates to one citywide mix;
  only types with 30+ requests in every group are used.

### SQL highlights

| Technique | Query |
|---|---|
| Product-limit survival estimate with running sums over a generated hourly grid (`generate_series`, `exp(sum(ln(...)))` window, GROUPING SETS for "all categories") | `sql/02_km_view.sql` |
| Rolling median and MAD baseline per weekday via `LATERAL`, robust z-scores, the complaint type that moved most | `a04_daily_anomalies.sql` |
| Direct standardisation with CTEs | `a09_equity_resolution.sql` |
| Two-proportion 95% intervals per complaint type | `a17_within_type_gap.sql` |
| Population-weighted quintiles with a cumulative window sum | `sql/01_models.sql` (`dim_zip`) |
| Year-over-year change with `LAG`, ranks with `RANK()` | `a06`, `a13` |
| Running backlog (created minus closed) | `a05_backlog.sql` |

### Performance

Measured with `EXPLAIN ANALYZE` on 6.7 million rows (`docs/PERFORMANCE.md`):

- **Survival curves:** computing them takes 17.9 s, so they are stored in a materialized view that the dashboard
  reads in 0.04 s. The view is rebuilt once per data load.
- **Index:** a (category, created_date) index makes a one-category, one-month query about 144x faster (9.6 ms vs
  1,372 ms).
- **Full-table queries:** they run in 1.4-20 s. They read every row anyway, so the planner correctly uses
  sequential scans.

## Other findings

- **Volume:** 3,224,723 requests in 2023 and 3,457,597 in 2024 (+7.2%). Residential noise rose most
  (+80,843, +27.1%), followed by heat and hot water (+14.5%); helicopter noise halved (-51.5%).
- **Agencies:** NYPD closes most requests within hours (median 1.1 h in 2024). Parks (median 620 h) and the taxi
  commission (1,736 h) are the slowest large agencies.
- **Unusual days:** 54 days were 4+ robust standard deviations from their usual level. The largest was
  29 Sep 2023 (17,962 requests vs a usual 9,435), driven by 3,194 water-leak reports against a usual 118: the
  day of the city's flash flooding. 25 Dec 2023 was the biggest drop.

## Dashboard

Open `dashboard/index.html` in any browser. It works offline. Add `?theme=light` or `?theme=dark` to the address
to fix the colour mode.

- One filter row (year, borough, category) drives every chart. Each chart's note says which filters apply to it.
- Every chart has a **Table** button with the same numbers as a table, and hover details.
- The charts are: weekly volume, requests by category (click a bar to filter), a ZIP map of the per-capita rate or
  the 7-day closure rate, survival curves by income, the within-type gap chart, raw vs adjusted rates, and unusual
  days.
- The colours were checked for colour-blind readers with a contrast and colour-vision validator. The map and the
  income groups use one-hue blue ramps.

A Tableau Public version is live
[here](https://public.tableau.com/app/profile/ryan.hui1274/viz/NYC311ServiceRequests2023-2024/NYC311dashboard):
key figures, weekly requests, requests by category, raw vs adjusted 24-hour closure by income quintile, and
how long requests stay open, with year, borough and category filters. It is built from `bi/nyc311_tableau.xlsx`.

### Power BI report

`powerbi/NYC311.pbix` is a two-page Power BI report built from the same extracts (PDF export:
[`powerbi/NYC311.pdf`](powerbi/NYC311.pdf)).

- **Overview:** year, borough and category slicers; cards for requests and the 24-hour, 7-day and still-open
  shares; weekly requests; requests by category; and requests per 1,000 residents a year by borough.
- **Income and closing time:** the raw vs complaint-mix-adjusted 24-hour closure rate by income fifth, and the
  Kaplan-Meier curves of how long requests stay open.
- **Model:** a star schema (a borough dimension related one-to-many to the weekly fact table), Power Query
  sources behind a `DataFolder` parameter, and DAX measures such as
  `Closed in 24 h % = DIVIDE ( SUM ( Weekly[closed_24h] ), [Requests] )` and a per-capita rate that divides by the
  number of years selected.
- **Source as text:** `powerbi/NYC311.pbip` is the same report as a Power BI Project (`model.bim` and
  `report.json`), written by `src/08_powerbi_project.py`, so the model and layout can be reviewed in a diff.
  To open it, set the `DataFolder` parameter to your copy of this repo and refresh.

The report's totals match the HTML and Tableau versions: 6,682,320 requests, 58.4% closed within 24 hours, 79.0%
within 7 days and 1.9% still open (2023 alone: 3,224,723 requests and 57.6%).

![Power BI overview page](docs/powerbi_overview.png)
![Power BI income page](docs/powerbi_income.png)

A full-page screenshot of the HTML dashboard is in `docs/dashboard_screenshot.png`. To rebuild it in Tableau Public or Power BI by hand, see
[docs/REBUILD_IN_TABLEAU_POWERBI.md](docs/REBUILD_IN_TABLEAU_POWERBI.md); the CSV extracts are in `bi/`.

## Reproduce

Needs Python 3.11+ (`pandas`, `psycopg[binary]`, `shapely`) and PostgreSQL 14+ (tested on 18).

```powershell
python src/01_download.py 2024 2023      # about 1-2 hours; re-run to fill any FAILED weeks
python src/01b_download_census.py
python src/01c_download_geo.py
# a local database: either your own PostgreSQL, or a private one in this folder:
powershell -File src/pg_local.ps1 init
powershell -File src/pg_local.ps1 start
python src/02_load_pg.py
python src/03_build_and_test.py          # builds the schema and runs the 10 tests
python src/04_run_analysis.py
python src/05_build_dashboard.py
python src/06_performance.py
python src/07_tableau_workbook.py
python src/08_powerbi_project.py          # then open powerbi/NYC311.pbip in Power BI Desktop and refresh
```

To use an existing PostgreSQL server, set `NYC311_DSN`, e.g.
`host=localhost port=5432 user=postgres dbname=nyc311`.

## Data and licences

| Data | Source | Licence / terms |
|---|---|---|
| 311 Service Requests, 2023-2024 (dataset `erm2-nwe9`) | [NYC Open Data](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2020-to-Present/erm2-nwe9) | Free to use under the [NYC Open Data Terms of Use](https://www.nyc.gov/home/terms-of-use.page) |
| Median household income (B19013) and population (B01003) by ZCTA, ACS 2018-2022 5-year | [U.S. Census Bureau](https://www2.census.gov/programs-surveys/acs/summary_file/2022/table-based-SF/) | Public domain (U.S. government work) |
| Modified ZIP Code Tabulation Areas (dataset `pri4-ifjk`) | [NYC Open Data / NYC DOHMH](https://data.cityofnewyork.us/Health/Modified-Zip-Code-Tabulation-Areas-MODZCTA-/pri4-ifjk) | NYC Open Data Terms of Use |
| Population by borough, 2020 (dataset `xywu-7bv9`) | NYC Open Data / NYC Department of City Planning | NYC Open Data Terms of Use |

Closure status is as of the download on 6 Dec 2026 (latest closure in the data: 4 Dec 2026). Raw data is not
committed (`data/` is git-ignored); the scripts download it.
