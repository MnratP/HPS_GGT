"""Step 3: turn the raw pulls into Power BI-ready tables.
Usage: python3 build_summary.py <out_dir> [dim_province.csv]
Reads : out_dir/timeseries_weekly.csv, out_dir/region.csv, out_dir/brand_status.csv  (from fetch_trends.py)
Writes (in out_dir):
  brand_period_growth.csv : 5 yearly periods per brand + growth_pct (blank when there is no valid base)
  brand_trend_status.csv  : one row per brand: status (ok / all_zero / no_data) and has_trends_data (True/False)
  brand_region.csv        : provinces with interest > 0 per brand, English + Thai names (value 100 = top province)
Period 5 = most recent 365 days of the pull, period 1 = oldest.
"""
import os, sys
import numpy as np
import pandas as pd

d = sys.argv[1]
prov_f = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "dim_province.csv")

ts = pd.read_csv(os.path.join(d, "timeseries_weekly.csv"), parse_dates=["date"])
rg = pd.read_csv(os.path.join(d, "region.csv"))
st = pd.read_csv(os.path.join(d, "brand_status.csv"))
prov = pd.read_csv(prov_f)

# ---- status flag
st["has_trends_data"] = st["status"].eq("ok")
st[["clean_brand", "search_term", "status", "max_interest", "has_trends_data"]] \
    .to_csv(os.path.join(d, "brand_trend_status.csv"), index=False, encoding="utf-8-sig")

# ---- growth by yearly period
last = ts["date"].max()
ts["period"] = 5 - ((last - ts["date"]).dt.days // 365)
ts = ts[ts["period"].between(1, 5)]
g = ts.groupby(["clean_brand", "period"], as_index=False).agg(
    interest_avg=("interest", "mean"), weeks=("date", "nunique"),
    period_start=("date", "min"), period_end=("date", "max"))
g = g.sort_values(["clean_brand", "period"])
prev = g.groupby("clean_brand")["interest_avg"].shift(1)
g["growth_pct"] = np.where(prev > 0, g["interest_avg"] / prev - 1, np.nan)   # no growth from a zero base
g = g.merge(st[["clean_brand", "status"]], on="clean_brand", how="left")
g.loc[g["status"] != "ok", "growth_pct"] = np.nan
g.to_csv(os.path.join(d, "brand_period_growth.csv"), index=False, encoding="utf-8-sig")

# ---- regions
rg = rg.rename(columns={"geoCode": "region_iso", "geoName": "province_th_trends", "interest": "interest_index"})
rg = rg[rg["interest_index"] > 0]
rg = rg.merge(prov, on="region_iso", how="left")
missing = rg["province_en"].isna().sum()
if missing: print(f"WARNING: {missing} region rows have a code not in dim_province.csv")
rg[["clean_brand", "search_term", "region_iso", "province_en", "province_th", "interest_index"]] \
    .to_csv(os.path.join(d, "brand_region.csv"), index=False, encoding="utf-8-sig")

print(f"brands: {st['clean_brand'].nunique()}  status: {st['status'].value_counts().to_dict()}")
print("wrote brand_period_growth.csv, brand_trend_status.csv, brand_region.csv")
