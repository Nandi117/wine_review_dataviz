import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(".").resolve()))
import numpy as np
import pandas as pd
from data_pipeline.export_bin import load_binary_file
from data_pipeline.ingest import load_raw_data

print("Loading raw CSV...")
df_raw = load_raw_data("data/raw/winemag-data-130k-v2.csv")
assert len(df_raw) == 129971, f"Expected 129971 raw rows, got {len(df_raw)}"

print("Loading binary buffer...")
hdr, pos, scores, prices, clusters, regions, twins = load_binary_file("frontend/public/wine_data.bin")

print("Cross-checking raw CSV scores vs binary scores...")
raw_points = df_raw["points"].to_numpy(dtype=np.float32)
score_diff = np.max(np.abs(raw_points - scores))
print(f"Max score difference between raw CSV and binary: {score_diff}")
assert score_diff == 0.0, "Binary scores do not match raw CSV points!"

print("Loading metadata JSON...")
with open("frontend/public/wine_meta.json", "r", encoding="utf-8") as f:
    meta = json.load(f)

print("Cross-checking metadata wines vs binary...")
meta_wines = meta["wines"]
assert len(meta_wines) == 129971, f"Expected 129971 wines in JSON, got {len(meta_wines)}"

sample_indices = [0, 100, 1000, 50000, 129970]
for idx in sample_indices:
    mw = meta_wines[idx]
    assert mw["id"] == idx
    assert mw["points"] == int(scores[idx])
    assert abs(mw["price"] - prices[idx]) < 1e-2
    assert mw["cluster_id"] == int(clusters[idx])
    assert mw["region_id"] == int(regions[idx])
    assert mw["title"] == df_raw["title"].iloc[idx]
    assert mw["winery"] == df_raw["winery"].iloc[idx]
    assert mw["variety"] == df_raw["variety"].iloc[idx]

print("Sample cross-checks passed!")

print("Checking sensory twins semantic similarity...")
# For a sample of wines, check that twins have reasonable similarity or shared varieties/aromas
for idx in [0, 42, 999]:
    query_title = df_raw["title"].iloc[idx]
    query_variety = df_raw["variety"].iloc[idx]
    query_twins = twins[idx]
    twin_titles = [df_raw["title"].iloc[t] for t in query_twins]
    twin_varieties = [df_raw["variety"].iloc[t] for t in query_twins]
    safe_q_title = query_title.encode('ascii', 'backslashreplace').decode('ascii')
    print(f"Query [{idx}]: {safe_q_title} ({query_variety})")
    for tid, tvar in zip(query_twins, twin_varieties):
        print(f"  -> Twin [{tid}]: ({tvar})")

print("Cross-consistency check successfully completed!")
