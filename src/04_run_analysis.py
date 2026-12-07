"""Run every sql/analysis/*.sql query and save the result to outputs/<name>.csv (also printed)."""
import os, glob, sys, time
import pandas as pd
from common import connect, query_df, SQL, OUT

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
con = connect()
os.makedirs(OUT, exist_ok=True)
only = sys.argv[1:]
for f in sorted(glob.glob(os.path.join(SQL, "analysis", "*.sql"))):
    name = os.path.splitext(os.path.basename(f))[0]
    if only and not any(name.startswith(o) for o in only):
        continue
    t0 = time.time()
    df = query_df(con, open(f, encoding="utf-8").read())
    df.to_csv(os.path.join(OUT, name + ".csv"), index=False)
    print(f"=== {name}: {len(df)} rows, {time.time() - t0:.1f}s")
    print(df.head(40).to_string(index=False), "\n")
