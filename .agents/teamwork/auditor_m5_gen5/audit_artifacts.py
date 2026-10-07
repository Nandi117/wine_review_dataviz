import struct
import json
import os
import sys
import numpy as np

if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

bin_path = r'frontend/public/wine_data.bin'
meta_path = r'frontend/public/wine_meta.json'

print(f'=== BINARY ARTIFACT FORENSICS: {bin_path} ===')
file_size = os.path.getsize(bin_path)
print(f'File size on disk: {file_size} bytes')

with open(bin_path, 'rb') as f:
    header_bytes = f.read(64)

header = struct.unpack('<IIIIIIIIIIIIIIII', header_bytes)
magic, version, N, k, k_neigh, flags = header[:6]
off_pos, off_scores, off_prices, off_clusters, off_regions, off_neighbors = header[6:12]
reserved = header[12:]

print(f'Header Magic: 0x{magic:08X}')
print(f'Version: {version}')
print(f'Record Count N: {N}')
print(f'Cluster Count k: {k}')
print(f'k_neighbors: {k_neigh}')
print(f'Flags: {flags}')
print(f'Offsets: pos={off_pos}, scores={off_scores}, prices={off_prices}, clusters={off_clusters}, regions={off_regions}, neighbors={off_neighbors}')
print(f'Reserved: {reserved}')

expected_size = 64 + 44 * N
print(f'Expected size (64 + 44*{N}): {expected_size} bytes')
assert file_size == expected_size, f'File size mismatch: {file_size} != {expected_size}'
assert magic == 0x454E4957, f'Magic mismatch: {hex(magic)}'
assert version == 1, f'Version mismatch: {version}'
assert N == 129971, f'Record count mismatch: {N}'
assert k_neigh == 5, f'Neighbors count mismatch: {k_neigh}'
assert off_pos == 64
assert off_scores == 64 + 12 * N
assert off_prices == 64 + 16 * N
assert off_clusters == 64 + 20 * N
assert off_regions == 64 + 22 * N
assert off_neighbors == 64 + 24 * N

with open(bin_path, 'rb') as f:
    buf = f.read()

positions = np.frombuffer(buf, dtype='<f4', count=N*3, offset=off_pos).reshape((N, 3))
scores = np.frombuffer(buf, dtype='<f4', count=N, offset=off_scores)
prices = np.frombuffer(buf, dtype='<f4', count=N, offset=off_prices)
clusters = np.frombuffer(buf, dtype='<u2', count=N, offset=off_clusters)
regions = np.frombuffer(buf, dtype='<u2', count=N, offset=off_regions)
neighbors = np.frombuffer(buf, dtype='<u4', count=N*5, offset=off_neighbors).reshape((N, 5))

print('\n=== NUMERICAL INTEGRITY VERIFICATION ===')
print(f'Positions shape: {positions.shape}, dtype: {positions.dtype}')
assert np.all(np.isfinite(positions)), 'Non-finite positions!'
radii = np.linalg.norm(positions, axis=1)
print(f'Positions radii: min={radii.min():.4f}, max={radii.max():.4f}, mean={radii.mean():.4f}')
assert radii.max() <= 1.00001, f'Position max radius exceeded 1.0: {radii.max()}'

print(f'Scores: min={scores.min():.1f}, max={scores.max():.1f}, mean={scores.mean():.2f}')
assert scores.min() >= 80.0 and scores.max() <= 100.0, f'Invalid score range: [{scores.min()}, {scores.max()}]'
high_scores = int((scores >= 92.0).sum())
print(f'Scores >= 92.0 (emissive bloom candidates): {high_scores} ({high_scores/N*100:.2f}%)')

print(f'Prices: min={prices.min():.2f}, max={prices.max():.2f}, median={float(np.median(prices)):.2f}')
assert prices.min() > 0, f'Non-positive price found: {prices.min()}'

print(f'Clusters: min={clusters.min()}, max={clusters.max()}, unique={len(np.unique(clusters))}')
assert clusters.min() == 0 and clusters.max() == k - 1
assert len(np.unique(clusters)) == k

print(f'Regions: min={regions.min()}, max={regions.max()}, unique={len(np.unique(regions))}')

print(f'Neighbors shape: {neighbors.shape}, dtype: {neighbors.dtype}')
assert neighbors.dtype == np.uint32
assert (neighbors >= 0).all() and (neighbors < N).all()

# Vectorized self-loop check:
self_match_mask = (neighbors == np.arange(N)[:, None])
self_loops = int(np.sum(self_match_mask))
print(f'Self loops count: {self_loops}')
assert self_loops == 0, f'Found {self_loops} self-loops!'

# Distinct neighbors check:
sorted_nb = np.sort(neighbors, axis=1)
diffs = sorted_nb[:, 1:] - sorted_nb[:, :-1]
has_duplicates = np.any(diffs == 0, axis=1)
duplicate_neighbors = int(np.sum(has_duplicates))
print(f'Rows with duplicate neighbors count: {duplicate_neighbors}')
assert duplicate_neighbors == 0, f'Found {duplicate_neighbors} duplicate neighbors!'

print('\n=== METADATA ARTIFACT FORENSICS: ' + meta_path + ' ===')
meta_size = os.path.getsize(meta_path)
print(f'Metadata JSON size on disk: {meta_size} bytes ({meta_size / (1024*1024):.2f} MB)')

with open(meta_path, 'r', encoding='utf-8') as f:
    meta = json.load(f)

print(f'Meta keys: {list(meta.keys())}')
print(f'Meta record_count: {meta.get("record_count")}')
print(f'Meta cluster_count: {meta.get("cluster_count")}')
print(f'Meta clusters array length: {len(meta.get("clusters", []))}')
print(f'Meta regions array length: {len(meta.get("regions", []))}')
print(f'Meta wines array length: {len(meta.get("wines", []))}')

assert meta['record_count'] == N
assert meta['cluster_count'] == k
assert len(meta['clusters']) == k
assert len(meta['wines']) == N

# Sample cluster profile
print('\nSample Cluster 0:', meta['clusters'][0])
# Sample wine entry
print('\nSample Wine 0:', meta['wines'][0])
print('\nSample Wine 129970:', meta['wines'][-1])

print('\n>>> ALL FORENSIC CHECKS PASSED EMPIRICALLY! <<<')
