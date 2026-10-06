import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(".").resolve()))
import numpy as np
from data_pipeline.export_bin import load_binary_file

bin_path = Path("frontend/public/wine_data.bin")
meta_path = Path("frontend/public/wine_meta.json")

print("Checking wine_data.bin...")
assert bin_path.exists(), "wine_data.bin does not exist"
size = bin_path.stat().st_size
print(f"wine_data.bin size: {size}")
assert size == 5718788, f"Expected 5718788, got {size}"

buf = bin_path.read_bytes()
header_tuple = struct.unpack("<IIIIIIIIIIIIIIII", buf[:64])
magic, version, n, k, k_neigh, flags = header_tuple[:6]
offsets = header_tuple[6:12]
reserved = header_tuple[12:16]

print(f"magic: {hex(magic)}, version: {version}, n: {n}, k: {k}, k_neigh: {k_neigh}, flags: {flags}")
print(f"offsets: {offsets}")
print(f"reserved: {reserved}")

assert magic == 0x454E4957, f"Invalid magic {hex(magic)}"
assert version == 1, f"Invalid version {version}"
assert n == 129971, f"Invalid record count {n}"
assert k_neigh == 5, f"Invalid k_neigh {k_neigh}"
assert reserved == (0, 0, 0, 0), f"Reserved not zero: {reserved}"

# Check TypedArray alignment
assert offsets[0] % 4 == 0, f"Offset positions {offsets[0]} not 4-byte aligned"
assert offsets[1] % 4 == 0, f"Offset scores {offsets[1]} not 4-byte aligned"
assert offsets[2] % 4 == 0, f"Offset prices {offsets[2]} not 4-byte aligned"
assert offsets[3] % 2 == 0, f"Offset clusters {offsets[3]} not 2-byte aligned"
assert offsets[4] % 2 == 0, f"Offset regions {offsets[4]} not 2-byte aligned"
assert offsets[5] % 4 == 0, f"Offset neighbors {offsets[5]} not 4-byte aligned"
print(f"TypedArray alignments verified: Float32Array (4B), Uint16Array (2B), Uint32Array (4B).")

hdr, pos, scores, prices, clusters, regions, twins = load_binary_file(bin_path)

assert pos.shape == (129971, 3), f"pos shape {pos.shape}"
assert pos.dtype == np.float32, f"pos dtype {pos.dtype}"
radii = np.linalg.norm(pos, axis=1)
print(f"pos radii: min={radii.min():.4f}, max={radii.max():.4f}, mean={radii.mean():.4f}")
assert np.all(np.isfinite(pos)), "pos has NaN/Inf"
assert radii.max() <= 1.00001, f"Max radius exceeds 1.0: {radii.max()}"

assert scores.shape == (129971,), f"scores shape {scores.shape}"
assert scores.dtype == np.float32, f"scores dtype {scores.dtype}"
print(f"scores range: min={scores.min()}, max={scores.max()}")
assert np.all(np.isfinite(scores)), "scores has NaN/Inf"

assert prices.shape == (129971,), f"prices shape {prices.shape}"
assert prices.dtype == np.float32, f"prices dtype {prices.dtype}"
print(f"prices range: min={prices.min()}, max={prices.max()}")
assert np.all(np.isfinite(prices)), "prices has NaN/Inf"

assert clusters.shape == (129971,), f"clusters shape {clusters.shape}"
assert clusters.dtype == np.uint16, f"clusters dtype {clusters.dtype}"
print(f"clusters unique: {np.unique(clusters)}")

assert regions.shape == (129971,), f"regions shape {regions.shape}"
assert regions.dtype == np.uint16, f"regions dtype {regions.dtype}"
print(f"regions unique count: {len(np.unique(regions))}")

assert twins.shape == (129971, 5), f"twins shape {twins.shape}"
assert twins.dtype == np.uint32, f"twins dtype {twins.dtype}"

# Check self-loops
self_loops = np.any(twins == np.arange(129971)[:, None])
print(f"Self loops exist: {self_loops}")
assert not self_loops, "Self loops detected in twins!"

# Check duplicate neighbors per row
# Fast vectorized check: sort each row, check difference between adjacent elements != 0
sorted_twins = np.sort(twins, axis=1)
diffs = np.diff(sorted_twins, axis=1)
has_dupes = np.any(diffs == 0)
print(f"Duplicate neighbors per row exist: {has_dupes}")
assert not has_dupes, "Duplicate neighbors in some rows!"

# Check index range
assert twins.min() >= 0 and twins.max() < 129971, f"Twin index out of bounds: min={twins.min()}, max={twins.max()}"

print("Checking wine_meta.json...")
assert meta_path.exists(), "wine_meta.json does not exist"
print(f"wine_meta.json size: {meta_path.stat().st_size} bytes")
with open(meta_path, "r", encoding="utf-8") as f:
    meta = json.load(f)

assert meta["record_count"] == 129971, f"meta record_count {meta['record_count']}"
assert meta["cluster_count"] == k, f"meta cluster_count {meta['cluster_count']}"
assert len(meta["clusters"]) == k, f"meta clusters length {len(meta['clusters'])}"
assert len(meta["wines"]) == 129971, f"meta wines length {len(meta['wines'])}"
assert len(meta["regions"]) == len(np.unique(regions)), f"meta regions mismatch: {len(meta['regions'])}"

print("Checking wine summary fields...")
first_wine = meta["wines"][0]
safe_title = first_wine['title'].encode('ascii', 'backslashreplace').decode('ascii')
print(f"First wine ID: {first_wine['id']}, title: {safe_title}")
required_keys = {"id", "title", "winery", "variety", "points", "price", "cluster_id", "region_id", "description", "aroma_tags"}
assert required_keys.issubset(first_wine.keys()), f"Missing keys in wine item: {required_keys - set(first_wine.keys())}"

print("ALL DIRECT CONTRACT VERIFICATIONS PASSED SUCCESSFULLY!")
