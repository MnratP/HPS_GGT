"""Step 3: turn raw pulls into Power BI-ready tables.
Usage: python3 build_summary.py <out_dir>
Writes: brand_period_growth.csv (5 yearly periods + growth %), brand_region.csv (index + share within brand)
Period 5 = most recent 365 days of the pull, period 1 = oldest.
"""
import sys, os
import pandas as pd
d = sys.argv[1]

ts = pd.read_csv(os.path.join(d, "timeseries_weekly.csv"), parse_dates=["date"])
ts["interest_norm"] = ts["interest"] / ts["anchor_mean_batch"].where(ts["anchor_mean_batch"] > 0)  # in multiples of the anchor's average
last = ts["date"].max()
ts["period"] = 5 - ((last - ts["date"]).dt.days // 365)          # 5 = latest year
ts = ts[ts["period"].between(1, 5)]
p = ts.groupby(["clean_brand", "period"], as_index=False).agg(
    interest_avg=("interest", "mean"), interest_norm_avg=("interest_norm", "mean"), weeks=("date", "nunique"))
p = p.sort_values(["clean_brand", "period"])
p["growth_pct"] = p.groupby("clean_brand")["interest_norm_avg"].pct_change()
mx = ts.groupby("clean_brand")["interest"].max().rename("max_interest")
p = p.merge(mx, on="clean_brand")
p["low_resolution"] = p["max_interest"] < 5        # brand too small vs batch -> integers too coarse
p.to_csv(os.path.join(d, "brand_period_growth.csv"), index=False, encoding="utf-8-sig")

rg = pd.read_csv(os.path.join(d, "region.csv"))
rg["region_share"] = rg["interest"] / rg.groupby("clean_brand")["interest"].transform("sum").where(lambda s: s > 0)
rg.rename(columns={"geoName": "region_name", "geoCode": "region_iso", "interest": "interest_index"}) \
  .to_csv(os.path.join(d, "brand_region.csv"), index=False, encoding="utf-8-sig")
print("wrote brand_period_growth.csv, brand_region.csv")
