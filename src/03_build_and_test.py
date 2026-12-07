"""Build the star schema (sql/01_models.sql) and run every data test in sql/tests/.

A test is a query that returns the rows that break a rule; zero rows = PASS.
Writes outputs/test_report.md. Exit code 1 if any test fails.
"""
import os, sys, glob, time
from common import connect, run_sql_file, query_df, SQL, OUT

con = connect()
if "--tests-only" not in sys.argv:
    t0 = time.time()
    run_sql_file(con, os.path.join(SQL, "01_models.sql"))
    print(f"models built in {time.time() - t0:.0f}s")
    t0 = time.time()
    run_sql_file(con, os.path.join(SQL, "02_km_view.sql"))
    print(f"Kaplan-Meier view built in {time.time() - t0:.0f}s")

os.makedirs(OUT, exist_ok=True)
lines, failed = ["# Data test report", "", "| Test | Rule | Result |", "|---|---|---|"], 0
for f in sorted(glob.glob(os.path.join(SQL, "tests", "*.sql"))):
    text = open(f, encoding="utf-8").read()
    rule = next((l.split("name:", 1)[1].strip() for l in text.splitlines() if "name:" in l), "")
    df = query_df(con, text)
    ok = len(df) == 0
    failed += not ok
    name = os.path.basename(f)
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        print(df.head(10).to_string(index=False))
    lines.append(f"| `{name}` | {rule} | {'PASS' if ok else 'FAIL (' + str(len(df)) + ' rows)'} |")
open(os.path.join(OUT, "test_report.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
sys.exit(1 if failed else 0)
