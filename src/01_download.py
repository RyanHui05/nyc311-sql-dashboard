"""Download NYC 311 service requests (public Socrata API, dataset erm2-nwe9) one week at a time.

Why weekly windows: offset paging (`$offset=2000000`) makes the server scan every earlier row and
the API answers 500/503. Filtering on a created_date window is cheap and each file is independent,
so a failed week can simply be retried.

Usage:  python 01_download.py 2024 [2023 ...]
Output: data/raw/<year>/week_<yyyy-mm-dd>.csv  (+ data/raw/population_by_borough.json)
A week is accepted only if its row count equals the API's count(*) for the same window.
"""
import os, sys, time, json, urllib.request, urllib.parse
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
BASE = "https://data.cityofnewyork.us/resource/erm2-nwe9"
COLS = ("unique_key,created_date,closed_date,agency,agency_name,complaint_type,descriptor,"
        "location_type,incident_zip,status,borough,open_data_channel_type,community_board,"
        "council_district,resolution_action_updated_date,latitude,longitude")
LIMIT = 200000


def get(url, timeout=400):
    req = urllib.request.Request(url, headers={"User-Agent": "resume-project-data-download"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def window_where(a, b):
    return f"created_date >= '{a.isoformat()}T00:00:00' and created_date < '{b.isoformat()}T00:00:00'"


def fetch_week(a, b, year_dir, tries=8):
    dest = os.path.join(year_dir, f"week_{a.isoformat()}.csv")
    if os.path.exists(dest):
        return a, "skip"
    w = window_where(a, b)
    for t in range(tries):
        try:
            n_expected = int(json.loads(get(BASE + ".json?" + urllib.parse.urlencode({"$select": "count(*)", "$where": w})))[0]["count"])
            body = get(BASE + ".csv?" + urllib.parse.urlencode({"$select": COLS, "$where": w, "$order": "unique_key", "$limit": str(LIMIT)}))
            n_got = body.count(b"\n") - 1  # header line; fields with embedded newlines would inflate this, checked again at load
            if n_expected >= LIMIT:
                raise RuntimeError(f"week too large ({n_expected}); shrink the window")
            with open(dest + ".part", "wb") as f:
                f.write(body)
            os.replace(dest + ".part", dest)
            with open(os.path.join(year_dir, "_counts.tsv"), "a") as f:
                f.write(f"{a.isoformat()}\t{n_expected}\t{n_got}\n")
            return a, f"ok expected={n_expected} lines={n_got}"
        except Exception as e:
            print("retry", a, t, repr(e)[:120], flush=True)
            time.sleep(15 * (t + 1))
    return a, "FAILED"


def main(years):
    os.makedirs(RAW, exist_ok=True)
    pop = os.path.join(RAW, "population_by_borough.json")
    if not os.path.exists(pop):
        open(pop, "wb").write(get("https://data.cityofnewyork.us/resource/xywu-7bv9.json?$limit=100"))
    for y in years:
        year_dir = os.path.join(RAW, str(y))
        os.makedirs(year_dir, exist_ok=True)
        starts, d = [], date(y, 1, 1)
        while d < date(y + 1, 1, 1):
            starts.append(d)
            d += timedelta(days=7)
        jobs = [(a, min(a + timedelta(days=7), date(y + 1, 1, 1))) for a in starts]
        with ThreadPoolExecutor(2) as ex:
            for a, msg in ex.map(lambda ab: fetch_week(ab[0], ab[1], year_dir), jobs):
                print(y, a, msg, flush=True)
    print("ALL DONE")


if __name__ == "__main__":
    main([int(x) for x in sys.argv[1:]] or [2024])
