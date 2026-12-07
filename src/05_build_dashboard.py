"""Export the BI extracts and build the self-contained HTML dashboard.

1. Runs every query in sql/extracts/ and writes bi/<name>.csv: the flat tables a Tableau Public or
   Power BI rebuild needs (see docs/REBUILD_IN_TABLEAU_POWERBI.md).
2. Packs those tables, the analysis outputs (outputs/a*.csv) and simplified MODZCTA boundaries into
   one JSON blob and injects it into dashboard/template.html, writing dashboard/index.html.
   The HTML has no external dependencies (no CDN, no fonts, no map tiles), so it opens offline.

Run after 03_build_and_test.py and 04_run_analysis.py.
"""
import os, glob, json, math
import pandas as pd
from shapely.geometry import shape, mapping
from common import connect, query_df, SQL, OUT, RAW, ROOT

BI = os.path.join(ROOT, "bi")
DASH = os.path.join(ROOT, "dashboard")
os.makedirs(BI, exist_ok=True)

con = connect()
ext = {}
for f in sorted(glob.glob(os.path.join(SQL, "extracts", "*.sql"))):
    name = os.path.splitext(os.path.basename(f))[0]
    df = query_df(con, open(f, encoding="utf-8").read())
    df.to_csv(os.path.join(BI, name + ".csv"), index=False)
    ext[name] = df
    print(f"{name}: {len(df):,} rows")

snapshot = query_df(con, "SELECT max(closed_at) AS ts FROM fct_requests WHERE closed_at <= now()").ts[0]
tests = open(os.path.join(OUT, "test_report.md"), encoding="utf-8").read()
n_pass, n_fail = tests.count("| PASS |"), tests.count("| FAIL")


def out(name):
    return pd.read_csv(os.path.join(OUT, name + ".csv"))


# ---------- dimensions ---------------------------------------------------------------------
weekly = ext["e01_weekly_cube"]
CATS = (weekly.groupby("category").requests.sum().sort_values(ascending=False).index.tolist())
BOROS = ["BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND", "UNSPECIFIED"]
bpop = ext["e04_dim_borough"].set_index("borough").population_2020.to_dict()

# ---------- map: ZIP -> MODZCTA, simplified and pre-projected to SVG paths ---------------------
gj = json.load(open(os.path.join(RAW, "modzcta.geojson"), encoding="utf-8"))
dimzip = ext["e03_dim_zip"].set_index("zip")
zip_to_mod, mods = {}, []
lat0 = math.radians(40.7)
geoms = []
for feat in gj["features"]:
    p = feat["properties"]
    if not feat.get("geometry") or p["modzcta"] == "99999":
        continue
    g = shape(feat["geometry"]).simplify(0.0004, preserve_topology=True)
    geoms.append((p, g))
minx = min(g.bounds[0] for _, g in geoms); maxx = max(g.bounds[2] for _, g in geoms)
miny = min(g.bounds[1] for _, g in geoms); maxy = max(g.bounds[3] for _, g in geoms)
W = 600.0
sx = W / ((maxx - minx) * math.cos(lat0))
H = (maxy - miny) * sx
def proj(x, y):
    return (x - minx) * math.cos(lat0) * sx, (maxy - y) * sx
def ring_path(coords):
    pts = [proj(x, y) for x, y in coords]
    return "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z"
for p, g in geoms:
    polys = [g] if g.geom_type == "Polygon" else list(g.geoms)
    d = "".join(ring_path(pl.exterior.coords) + "".join(ring_path(r.coords) for r in pl.interiors) for pl in polys)
    members = [z.strip() for z in (p.get("zcta") or "").split(",") if z.strip()]
    inz = [z for z in members if z in dimzip.index]
    pop = float(dimzip.loc[inz, "population"].fillna(0).sum()) if inz else 0.0
    inc = dimzip.loc[inz].dropna(subset=["median_household_income", "population"])
    inc_w = (float((inc.median_household_income * inc.population).sum() / inc.population.sum())
             if len(inc) and inc.population.sum() > 0 else None)
    boro = dimzip.loc[inz, "borough"].mode().iloc[0] if inz else None
    idx = len(mods)
    for z in members:
        zip_to_mod[z] = idx
    mods.append({"id": p["modzcta"], "label": p.get("label") or p["modzcta"], "pop": round(pop),
                 "income": None if inc_w is None else round(inc_w), "borough": boro, "d": d})
zc = ext["e02_zip_cube"].copy()
zc["mod"] = zc.zip.map(zip_to_mod)
unmapped = zc[zc["mod"].isna()].requests.sum()
zc = zc.dropna(subset=["mod"])
zc["mod"] = zc["mod"].astype(int)
zc = zc.groupby(["year", "mod", "category"], as_index=False)[["requests", "closed_7d", "still_open"]].sum()
print(f"map: {len(mods)} MODZCTA areas, {unmapped:,} requests in ZIPs without a MODZCTA polygon")

# ---------- analysis outputs ------------------------------------------------------------------
km = out("a15_km_time_to_close")
km_hours = sorted(km.hours.unique().tolist())
km_obj = {c: {str(q): g.sort_values("hours").share_still_open.round(4).tolist()
              for q, g in km[km.category == c].groupby("income_quintile")}
          for c in km.category.unique()}
quint = out("a08_equity_volume")
quint = quint[quint.category == "All categories"][["income_quintile", "min_income", "max_income", "residents"]]

data = {
    "meta": {"snapshot": str(snapshot)[:16], "requests": int(weekly.requests.sum()),
             "tests_pass": n_pass, "tests_fail": n_fail,
             "unmapped_requests": int(unmapped)},
    "cats": CATS, "boros": BOROS, "boro_pop": {k: int(v) for k, v in bpop.items()},
    "weekly": [[int(r.year), str(r.week_start), BOROS.index(r.borough), CATS.index(r.category),
                int(r.requests), int(r.closed_24h), int(r.closed_7d), int(r.still_open)]
               for r in weekly.itertuples()],
    "mods": mods, "map_w": W, "map_h": round(H, 1),
    "zip": [[int(r.year), int(r.mod), CATS.index(r.category), int(r.requests), int(r.closed_7d), int(r.still_open)]
            for r in zc.itertuples()],
    "km_hours": km_hours, "km": km_obj,
    "km_summary": out("a16_km_summary").to_dict("records"),
    "quintiles": quint.to_dict("records"),
    "std": out("a09_equity_resolution").to_dict("records"),
    "gap": out("a17_within_type_gap").head(25).to_dict("records"),
    "gap_counts": out("a17_within_type_gap").verdict.value_counts().to_dict(),
    "gap_types": int(len(out("a17_within_type_gap"))),
    "anomalies": out("a04_daily_anomalies").to_dict("records"),
}
blob = json.dumps(data, separators=(",", ":"), default=lambda o: None if pd.isna(o) else str(o))
tpl = open(os.path.join(DASH, "template.html"), encoding="utf-8").read()
assert "/*__DATA__*/null" in tpl
html = tpl.replace("/*__DATA__*/null", blob)
open(os.path.join(DASH, "index.html"), "w", encoding="utf-8").write(html)
print(f"dashboard/index.html written ({len(html) / 1e6:.2f} MB)")
