# Query performance

PostgreSQL 18.0 on Windows 11, local private cluster; `fct_requests` holds 6,682,320 rows. Times are the median of 3 runs of `EXPLAIN (ANALYZE)` after one warm-up run (data in cache). Produced by `src/06_performance.py`.

## Analysis queries

| Query | Execution time | Most expensive step |
|---|---:|---|
| `a01_kpis_by_year` | 14.70 s | Aggregate |
| `a02_category_yoy` | 1.57 s | Seq Scan on fct_requests |
| `a03_type_movers` | 1.57 s | Aggregate |
| `a04_daily_anomalies` | 16.93 s | Bitmap Heap Scan on fct_requests |
| `a05_backlog` | 4.11 s | Seq Scan on fct_requests |
| `a06_agency_performance` | 11.17 s | Aggregate |
| `a07_slowest_types` | 10.12 s | Sort |
| `a08_equity_volume` | 1.42 s | Seq Scan on fct_requests |
| `a09_equity_resolution` | 19.89 s | CTE Scan |
| `a10_heat_by_quintile` | 1.53 s | Seq Scan on fct_requests |
| `a11_noise_hour_weekday` | 2.24 s | Bitmap Heap Scan on fct_requests |
| `a12_channel_shift` | 1.85 s | Seq Scan on fct_requests |
| `a13_borough_per_capita` | 1.74 s | Hash Join |
| `a14_data_quality_by_agency` | 1.54 s | Aggregate |
| `a15_km_time_to_close` | 0.04 s | Seq Scan on mv_km_curve |
| `a16_km_summary` | 10.96 s | Aggregate |
| `a17_within_type_gap` | 5.98 s | Sort |

## Why the survival curve is a materialized view

Building the Kaplan-Meier curves (60 quintile × category groups, 43,320 rows of hourly steps) takes **17.9 s** (`REFRESH MATERIALIZED VIEW mv_km_curve`). Reading the dashboard's slice from the view (`a15`) takes **0.04 s**, and the summary query `a16` takes its survival medians from the same view (its time goes on the closed-only medians, computed from `fct_requests` for comparison). The view is rebuilt once per data load, in `03_build_and_test.py`.

## Does the (category, created_date) index help?

A dashboard-style filter (one category, one month):

```sql
SELECT created_date, count(*) FROM fct_requests WHERE category = 'Heat & hot water' AND created_date BETWEEN '2024-01-01' AND '2024-01-31' GROUP BY 1
```

| Plan | Execution time | Most expensive step |
|---|---:|---|
| With the index | 9.6 ms | Aggregate |
| Index scans disabled | 1372.4 ms | Seq Scan on fct_requests |

The index makes this query about **144x faster**. Whole-table analysis queries (most of `a01`-`a17`) read every row anyway, so for them the planner correctly picks sequential scans.
