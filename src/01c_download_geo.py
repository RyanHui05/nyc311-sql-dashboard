"""Download NYC modified ZIP code tabulation area (MODZCTA) boundaries for the dashboard map.

Source: NYC Open Data, 'Modified Zip Code Tabulation Areas (MODZCTA)', dataset pri4-ifjk
(NYC Department of Health and Mental Hygiene). Each MODZCTA lists the census ZCTAs it combines
in its 'zcta' field, which is how our ZIP-level numbers are mapped onto it.
Output: data/raw/modzcta.geojson
"""
import os, json, time, urllib.request
from common import RAW

URL = "https://data.cityofnewyork.us/resource/pri4-ifjk.geojson?$limit=1000"
for t in range(6):
    try:
        body = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "resume-project-data-download"}),
                                      timeout=120).read()
        break
    except Exception as e:
        print("retry", t, repr(e)[:90])
        time.sleep(10 * (t + 1))
else:
    raise SystemExit("download failed")
gj = json.loads(body)
assert gj["type"] == "FeatureCollection" and len(gj["features"]) > 150, len(gj["features"])
open(os.path.join(RAW, "modzcta.geojson"), "wb").write(body)
print("features", len(gj["features"]), "keys", sorted(gj["features"][0]["properties"]))
