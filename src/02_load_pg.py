"""Load the downloaded files into PostgreSQL raw tables with COPY (fast bulk load).

Usage: python 02_load_pg.py
"""
import os, glob, json, time
from common import connect, run_sql_file, RAW, SQL

t0 = time.time()
con = connect()
run_sql_file(con, os.path.join(SQL, "00_raw_schema.sql"))

COLS = ("unique_key,created_date,closed_date,agency,agency_name,complaint_type,descriptor,location_type,"
        "incident_zip,status,borough,open_data_channel_type,community_board,council_district,"
        "resolution_action_updated_date,latitude,longitude")
files = sorted(glob.glob(os.path.join(RAW, "20*", "week_*.csv")))
with con.cursor() as cur:
    for i, fp in enumerate(files):
        with open(fp, "rb") as f, cur.copy(f"COPY raw_311 ({COLS}) FROM STDIN WITH (FORMAT csv, HEADER true)") as cp:
            while chunk := f.read(1 << 20):
                cp.write(chunk)
    print(f"raw_311: {len(files)} weekly files loaded")

    seen = {}
    for cf in glob.glob(os.path.join(RAW, "20*", "_counts.tsv")):
        for line in open(cf):
            w, api, lines = line.split()
            seen[w] = (w, int(api), int(lines))          # last write wins if a week was retried
    cur.executemany("INSERT INTO raw_download_counts VALUES (%s, %s, %s)", list(seen.values()))

    rows = json.load(open(os.path.join(RAW, "population_by_borough.json")))
    pop = [(r["borough"].strip().upper(), int(r["_2020"])) for r in rows
           if r["age_group"] == "Total Population" and r["borough"].strip() != "NYC Total"]
    cur.executemany("INSERT INTO raw_borough_population VALUES (%s, %s)", pop)

    with open(os.path.join(RAW, "acs2022_zcta.csv"), "rb") as f, \
            cur.copy("COPY raw_acs_zcta FROM STDIN WITH (FORMAT csv, HEADER true)") as cp:
        cp.write(f.read())

for t in ["raw_311", "raw_borough_population", "raw_acs_zcta"]:
    print(t, con.execute(f"SELECT count(*) FROM {t}").fetchone()[0])
print(f"done in {time.time() - t0:.0f}s")
