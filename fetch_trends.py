"""Step 2: pull Google Trends (unofficial, via pytrends) for the brand list.
Usage: python3 fetch_trends.py --brands brands.csv --anchor "Café Amazon" --out out_dir [--limit 30] [--offset 0]
Needs: pip install pytrends pandas
- Brands are sent 4 at a time + 1 anchor term (Trends allows max 5 terms per request).
- Resumable: finished batches are listed in out_dir/done_batches.txt; re-running skips them.
- Outputs (appended): out_dir/timeseries_weekly.csv , out_dir/region.csv
"""
import argparse, os, random, time
import pandas as pd
from pytrends.request import TrendReq

TIMEFRAME, GEO, BATCH = "today 5-y", "TH", 4
SLEEP = (10, 20)          # seconds between batches
MAX_RETRY = 8

ap = argparse.ArgumentParser()
ap.add_argument("--brands", required=True)
ap.add_argument("--anchor", required=True, help="search term present in every batch (used to scale batches together)")
ap.add_argument("--out", required=True)
ap.add_argument("--limit", type=int, default=None, help="only first N brands (pilot)")
ap.add_argument("--offset", type=int, default=0)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

b = pd.read_csv(a.brands)
b = b[b["search_term"].str.lower() != a.anchor.lower()].iloc[a.offset:]
if a.limit: b = b.head(a.limit)
term2brand = dict(zip(b["search_term"], b["clean_brand"]))
terms = list(term2brand)
batches = [terms[i:i + BATCH] for i in range(0, len(terms), BATCH)]

done_f = os.path.join(a.out, "done_batches.txt")
done = set(open(done_f).read().split()) if os.path.exists(done_f) else set()
ts_f, rg_f = os.path.join(a.out, "timeseries_weekly.csv"), os.path.join(a.out, "region.csv")

def append(df, path):
    df.to_csv(path, mode="a", header=not os.path.exists(path), index=False, encoding="utf-8-sig")

pt = TrendReq(hl="th-TH", tz=-420)   # pytrends tz = minutes WEST of UTC, so Thailand (UTC+7) = -420

def pull(kw):
    for n in range(MAX_RETRY):
        try:
            pt.build_payload(kw, timeframe=TIMEFRAME, geo=GEO)
            ts = pt.interest_over_time()
            time.sleep(random.uniform(3, 6))
            rg = pt.interest_by_region(resolution="REGION", inc_low_vol=True, inc_geo_code=True)
            return ts, rg
        except Exception as e:                      # typically HTTP 429
            wait = min(600, 60 * 2 ** n)
            print(f"  retry {n+1}/{MAX_RETRY} in {wait}s: {e}")
            time.sleep(wait)
    raise RuntimeError(f"gave up on batch {kw}")

for i, brands in enumerate(batches):
    bid = f"{a.offset}_{i}"
    if bid in done: continue
    kw = brands + [a.anchor]
    ts, rg = pull(kw)
    ts = ts[~ts["isPartial"].astype(bool)] if "isPartial" in ts else ts
    anchor_mean = float(ts[a.anchor].mean()) if len(ts) else 0.0

    t = ts[kw].reset_index().melt("date", var_name="search_term", value_name="interest")
    t["batch_id"], t["anchor_mean_batch"] = bid, anchor_mean
    first = (not done) and i == 0                   # keep anchor rows once only
    t = t[(t["search_term"] != a.anchor) | first]
    t["clean_brand"] = t["search_term"].map(term2brand).fillna(a.anchor)
    append(t, ts_f)

    r = rg[kw + ["geoCode"]].reset_index().melt(["geoName", "geoCode"], var_name="search_term", value_name="interest")
    r["batch_id"] = bid
    r = r[(r["search_term"] != a.anchor) | first]
    r["clean_brand"] = r["search_term"].map(term2brand).fillna(a.anchor)
    append(r, rg_f)

    with open(done_f, "a") as f: f.write(bid + "\n")
    done.add(bid)
    print(f"batch {i+1}/{len(batches)} ok  anchor_mean={anchor_mean:.1f}  {brands}")
    time.sleep(random.uniform(*SLEEP))
