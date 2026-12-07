"""ACS 2018-2022 5-year estimates by ZIP Code Tabulation Area, from the Census Bureau's public
table-based summary files (no API key needed; U.S. government work, public domain).

  B01003_E001 = total population
  B19013_E001 = median household income (2022 dollars)

Output: data/raw/acs2022_zcta.csv with columns zcta, population, median_household_income
"""
import os, io, csv, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
URL = "https://www2.census.gov/programs-surveys/acs/summary_file/2022/table-based-SF/data/5YRData/acsdt5y2022-{t}.dat"


def zcta_values(table, column):
    req = urllib.request.Request(URL.format(t=table), headers={"User-Agent": "resume-project-data-download"})
    text = urllib.request.urlopen(req, timeout=600).read().decode("utf-8")
    rows = csv.reader(io.StringIO(text), delimiter="|")
    header = next(rows)
    gi, ci = header.index("GEO_ID"), header.index(column)
    out = {}
    for r in rows:
        if r[gi].startswith("860Z200US"):          # ZCTA summary level
            out[r[gi][-5:]] = r[ci]
    return out


pop = zcta_values("b01003", "B01003_E001")
inc = zcta_values("b19013", "B19013_E001")
dest = os.path.join(RAW, "acs2022_zcta.csv")
with open(dest, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["zcta", "population", "median_household_income"])
    for z in sorted(pop):
        w.writerow([z, pop[z], inc.get(z, "")])
print("zctas:", len(pop), "with income:", sum(1 for z in pop if inc.get(z, "") not in ("", None)))
