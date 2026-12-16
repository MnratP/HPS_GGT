"""Step 1: build the brand list for the Google Trends pull.
Usage: python3 prep_brands.py <input.xlsx> <output.csv> [min_poi=200]
Input columns: clean_brand, poi_cnt. Output columns: clean_brand, poi_cnt, search_term, alt_term
"""
import re, sys
import pandas as pd

src, out = sys.argv[1], sys.argv[2]
min_poi = int(sys.argv[3]) if len(sys.argv) > 3 else 200

df = pd.read_excel(src)
df = df[df["poi_cnt"] >= min_poi].copy()

def split_name(name):
    # "English (ไทย)" -> primary "English", alt "ไทย"; otherwise whole name is the term
    m = re.match(r"^(.*?)\s*\((.*)\)\s*$", str(name).strip())
    return (m.group(1).strip(), m.group(2).strip()) if m else (str(name).strip(), "")

df[["search_term", "alt_term"]] = df["clean_brand"].apply(lambda n: pd.Series(split_name(n)))
df["key"] = df["search_term"].str.lower().str.replace(r"[^a-z0-9ก-๙]", "", regex=True)

# merge rows whose normalised term is identical (sum poi_cnt, keep the first/biggest name)
df = df.sort_values("poi_cnt", ascending=False)
agg = df.groupby("key", as_index=False).agg(
    clean_brand=("clean_brand", "first"), poi_cnt=("poi_cnt", "sum"),
    search_term=("search_term", "first"), alt_term=("alt_term", "first"))
agg = agg.sort_values("poi_cnt", ascending=False).drop(columns="key")
agg.to_csv(out, index=False, encoding="utf-8-sig")
print(f"{len(df)} rows >= {min_poi} -> {len(agg)} unique search terms -> {out}")
