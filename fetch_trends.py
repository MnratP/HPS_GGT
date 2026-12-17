"""Pull Google Trends one brand per request (no anchor) via pytrends.
Usage: python3 fetch_trends.py --brands brands_ge200.csv --out out_solo [--limit 20]
Needs: pip install pytrends pandas
- Each brand is its own 0-100 scale (same as the Trends website), geo = TH, last 5 years (weekly).
- Resumable: finished brands are recorded in out_dir/brand_status.csv; re-running skips them,
  so you can stop and restart at any time (also after HTTP 429 blocks).
- Outputs (appended): timeseries_weekly.csv, region.csv, brand_status.csv
  brand_status.status: ok | all_zero (Trends returned only zeros) | no_data (Trends returned nothing)
"""
import argparse, os, random, time
import pandas as pd
from pytrends.request import TrendReq

TIMEFRAME, GEO = "today 5-y", "TH"
SLEEP = (8, 15)        # seconds between brands
MAX_RETRY = 8

ap = argparse.ArgumentParser()
ap.add_argument("--brands", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--limit", type=int, default=None, help="only first N unfinished brands (pilot)")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
ts_f, rg_f, st_f = (os.path.join(a.out, n) for n in ("timeseries_weekly.csv", "region.csv", "brand_status.csv"))

b = pd.read_csv(a.brands).drop_duplicates("search_term")
done = set(pd.read_csv(st_f)["search_term"]) if os.path.exists(st_f) else set()
todo = b[~b["search_term"].isin(done)]
if a.limit: todo = todo.head(a.limit)
print(f"{len(b)} brands, {len(done)} done, {len(todo)} to pull")

def append(df, path):
    df.to_csv(path, mode="a", header=not os.path.exists(path), index=False, encoding="utf-8-sig")

pt = TrendReq(hl="th-TH", tz=-420)   # pytrends tz = minutes WEST of UTC; Thailand (UTC+7) = -420

def pull(term):
    for n in range(MAX_RETRY):
        try:
            pt.build_payload([term], timeframe=TIMEFRAME, geo=GEO)
            ts = pt.interest_over_time()
            time.sleep(random.uniform(3, 6))
            rg = pt.interest_by_region(resolution="REGION", inc_low_vol=True, inc_geo_code=True)
            return ts, rg
        except Exception as e:                      # typically HTTP 429
            wait = min(600, 60 * 2 ** n)
            print(f"  retry {n+1}/{MAX_RETRY} in {wait}s: {e}")
            time.sleep(wait)
    raise RuntimeError(f"gave up on {term}; re-run to continue from here")

for k, (_, row) in enumerate(todo.iterrows(), 1):
    term, brand = row["search_term"], row["clean_brand"]
    ts, rg = pull(term)
    if ts is None or ts.empty or term not in ts:
        status, mx = "no_data", 0
    else:
        if "isPartial" in ts: ts = ts[~ts["isPartial"].astype(bool)]
        t = ts[[term]].rename(columns={term: "interest"}).reset_index()
        t["search_term"], t["clean_brand"] = term, brand
        append(t, ts_f)
        mx = int(t["interest"].max()) if len(t) else 0
        status = "ok" if mx > 0 else "all_zero"
        if rg is not None and not rg.empty and term in rg:
            r = rg[[term, "geoCode"]].rename(columns={term: "interest"}).reset_index()
            r["search_term"], r["clean_brand"] = term, brand
            append(r, rg_f)
    append(pd.DataFrame([{"search_term": term, "clean_brand": brand, "status": status, "max_interest": mx}]), st_f)
    print(f"[{k}/{len(todo)}] {term}: {status} (max {mx})")
    time.sleep(random.uniform(*SLEEP))
