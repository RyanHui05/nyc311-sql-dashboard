# Data test report

| Test | Rule | Result |
|---|---|---|
| `t01_completeness.sql` | every downloaded week has exactly as many rows in fct_requests as the API's count(*) for that window | PASS |
| `t02_no_missing_days.sql` | every calendar day in the covered years has at least one request (no silent gaps in the download) | PASS |
| `t03_raw_to_fact_no_loss.sql` | no rows lost or duplicated between raw_311 and fct_requests | PASS |
| `t04_closure_logic.sql` | hours_to_close is set exactly when the closure is usable, and is never negative | PASS |
| `t05_category_coverage.sql` | the category mapping covers the data: 'Other' holds under 2% of requests | PASS |
| `t06_income_quintiles_balanced.sql` | population-weighted income quintiles each hold 15-25% of the residents of ranked ZIPs | PASS |
| `t07_key_fields_populated.sql` | key fields are mostly populated (borough missing < 1%, ZIP missing < 3%, created_at never missing) | PASS |
| `t08_zip_borough_consistency.sql` | a request's ZIP and borough agree for at least 98% of requests that have both | PASS |
| `t09_km_curve_monotone.sql` | Kaplan-Meier share still open starts at or below 1, never rises, and the risk set never grows | PASS |
| `t10_km_matches_simple_count.sql` | Kaplan-Meier at 7 days equals the plain share not closed within 168 h (no request is censored that early) | PASS |
