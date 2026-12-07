"""Measure query performance and write docs/PERFORMANCE.md (all numbers from this run).

1. EXPLAIN (ANALYZE) execution time for every analysis query, with the plan's most expensive node.
2. The Kaplan-Meier curve: rebuilding it (REFRESH MATERIALIZED VIEW) vs reading it from the view.
3. Index check: a dashboard-style filtered query with the (category, created_date) index on and off.
Each timing is the median of 3 runs after one warm-up run.
"""
import os, glob, json, statistics, platform
from common import connect, SQL, ROOT

con = connect()
pg_version = con.execute("SHOW server_version").fetchone()[0]
n_rows = con.execute("SELECT count(*) FROM fct_requests").fetchone()[0]


def explain(sql, runs=3):
    plans = []
    con.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + sql)          # warm-up
    for _ in range(runs):
        plans.append(con.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql).fetchone()[0][0])
    ms = statistics.median(p["Execution Time"] for p in plans)
    return ms, plans[0]["Plan"]


def costliest(plan):
    """The node with the largest exclusive (self) time, a rough 'where the time goes'."""
    best = (0.0, "")
    def walk(n):
        nonlocal best
        total = n.get("Actual Total Time", 0) * n.get("Actual Loops", 1)
        kids = sum(c.get("Actual Total Time", 0) * c.get("Actual Loops", 1) for c in n.get("Plans", []))
        self_t = total - kids
        label = n["Node Type"] + (f" on {n['Relation Name']}" if "Relation Name" in n else "")
        if self_t > best[0]:
            best = (self_t, label)
        for c in n.get("Plans", []):
            walk(c)
    walk(plan)
    return best[1]


def strip_comments(text):
    return "\n".join(l for l in text.splitlines() if not l.strip().startswith("--")).strip().rstrip(";")


lines = ["# Query performance", "",
         f"PostgreSQL {pg_version} on {platform.system()} {platform.release()}, local private cluster; "
         f"`fct_requests` holds {n_rows:,} rows. Times are the median of 3 runs of `EXPLAIN (ANALYZE)` "
         "after one warm-up run (data in cache). Produced by `src/06_performance.py`.", "",
         "## Analysis queries", "", "| Query | Execution time | Most expensive step |", "|---|---:|---|"]
results = {}
for f in sorted(glob.glob(os.path.join(SQL, "analysis", "*.sql"))):
    name = os.path.splitext(os.path.basename(f))[0]
    ms, plan = explain(strip_comments(open(f, encoding="utf-8").read()))
    results[name] = ms
    lines.append(f"| `{name}` | {ms / 1000:.2f} s | {costliest(plan)} |")
    print(name, f"{ms:.0f} ms")

# --- materialized view: rebuild vs read
import time
t = []
for _ in range(3):
    t0 = time.perf_counter(); con.execute("REFRESH MATERIALIZED VIEW mv_km_curve"); t.append(time.perf_counter() - t0)
refresh_s = statistics.median(t)
read_ms = results.get("a15_km_time_to_close")
n_groups, n_mv = con.execute("SELECT count(DISTINCT (category, income_quintile)), count(*) FROM mv_km_curve").fetchone()
lines += ["", "## Why the survival curve is a materialized view", "",
          f"Building the Kaplan-Meier curves ({n_groups} quintile × category groups, {n_mv:,} rows of hourly steps) takes "
          f"**{refresh_s:.1f} s** (`REFRESH MATERIALIZED VIEW mv_km_curve`). Reading the dashboard's slice from the view "
          f"(`a15`) takes **{read_ms / 1000:.2f} s**, and the summary query `a16` takes its survival medians from the same view (its time goes on the closed-only medians, computed from `fct_requests` for comparison). "
          "The view is rebuilt once per data load, in `03_build_and_test.py`."]

# --- index on / off
q = ("SELECT created_date, count(*) FROM fct_requests "
     "WHERE category = 'Heat & hot water' AND created_date BETWEEN '2024-01-01' AND '2024-01-31' GROUP BY 1")
on_ms, on_plan = explain(q)
con.execute("SET enable_indexscan = off; SET enable_bitmapscan = off; SET enable_indexonlyscan = off")
off_ms, off_plan = explain(q)
con.execute("RESET enable_indexscan; RESET enable_bitmapscan; RESET enable_indexonlyscan")
lines += ["", "## Does the (category, created_date) index help?", "",
          "A dashboard-style filter (one category, one month):", "", "```sql", q, "```", "",
          "| Plan | Execution time | Most expensive step |", "|---|---:|---|",
          f"| With the index | {on_ms:.1f} ms | {costliest(on_plan)} |",
          f"| Index scans disabled | {off_ms:.1f} ms | {costliest(off_plan)} |", "",
          f"The index makes this query about **{off_ms / on_ms:.0f}x faster**. Whole-table analysis queries "
          "(most of `a01`-`a17`) read every row anyway, so for them the planner correctly picks sequential scans."]

os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
open(os.path.join(ROOT, "docs", "PERFORMANCE.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
json.dump({"queries_ms": results, "km_refresh_s": refresh_s, "index_on_ms": on_ms, "index_off_ms": off_ms},
          open(os.path.join(ROOT, "outputs", "performance.json"), "w"), indent=2)
print(f"refresh {refresh_s:.1f}s; index on {on_ms:.1f} ms vs off {off_ms:.1f} ms")
