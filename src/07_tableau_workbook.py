"""One Excel workbook for Tableau Public's web editor: the dashboard extracts, pre-joined, one sheet per table.

    python src/07_tableau_workbook.py   -> bi/nyc311_tableau.xlsx

Pre-joining (borough population onto the weekly cube; ZIP population and income onto the ZIP cube) avoids setting
up relationships in the browser. Counts are unchanged; still-open requests stay in every denominator.
"""
import os
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BI, OUT = os.path.join(ROOT, "bi"), os.path.join(ROOT, "outputs")
QLAB = {1: "Q1 lowest income", 2: "Q2", 3: "Q3", 4: "Q4", 5: "Q5 highest income"}


def main():
    wk = pd.read_csv(os.path.join(BI, "e01_weekly_cube.csv"), parse_dates=["week_start"])
    boro = pd.read_csv(os.path.join(BI, "e04_dim_borough.csv"))
    wk = wk.merge(boro, on="borough", how="left")

    zc = pd.read_csv(os.path.join(BI, "e02_zip_cube.csv"), dtype={"zip": str})
    dz = pd.read_csv(os.path.join(BI, "e03_dim_zip.csv"), dtype={"zip": str})
    zc = zc.merge(dz.drop(columns="borough"), on="zip", how="left")
    zc["income_quintile"] = zc.income_quintile.map(QLAB)

    km = pd.read_csv(os.path.join(OUT, "a15_km_time_to_close.csv"))
    km["income_quintile"] = km.income_quintile.map(QLAB)
    eq = pd.read_csv(os.path.join(OUT, "a09_equity_resolution.csv"))
    eq["income_quintile"] = eq.income_quintile.map(QLAB)
    gap = pd.read_csv(os.path.join(OUT, "a17_within_type_gap.csv"))
    an = pd.read_csv(os.path.join(OUT, "a04_daily_anomalies.csv"), parse_dates=["day"])

    # sanity: the joins must not change any count
    assert wk.requests.sum() == pd.read_csv(os.path.join(BI, "e01_weekly_cube.csv")).requests.sum()
    no_pop = wk.loc[wk.population_2020.isna()]           # requests with no borough: kept, but no per-capita rate
    print("requests without a borough population:", f"{no_pop.requests.sum():,}", sorted(no_pop.borough.unique()))

    path = os.path.join(BI, "nyc311_tableau.xlsx")
    with pd.ExcelWriter(path) as xw:
        wk.to_excel(xw, sheet_name="weekly", index=False)
        zc.to_excel(xw, sheet_name="zip", index=False)
        km.to_excel(xw, sheet_name="survival", index=False)
        eq.to_excel(xw, sheet_name="equity", index=False)
        gap.to_excel(xw, sheet_name="within_type_gap", index=False)
        an.to_excel(xw, sheet_name="unusual_days", index=False)
    print(path, f"weekly={len(wk)} zip={len(zc)} survival={len(km)} equity={len(eq)} gap={len(gap)} days={len(an)}",
          f"requests={wk.requests.sum():,}", f"zip rows missing income={zc.income_quintile.isna().sum()}")


if __name__ == "__main__":
    main()
