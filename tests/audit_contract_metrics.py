"""
tests/audit_contract_metrics.py

Collects comprehensive empirical metrics for challenger_m5_1_gen5 handoff report.
"""

from __future__ import annotations

import json
import os
import struct
from pathlib import Path
import numpy as np

def main():
    bin_path = Path("frontend/public/wine_data.bin")
    assert bin_path.exists(), "Binary file missing"

    raw_bytes = bin_path.read_bytes()
    size = len(raw_bytes)

    header = struct.unpack("<16I", raw_bytes[:64])
    magic = header[0]
    version = header[1]
    n = header[2]
    k_clusters = header[3]
    k_neighbors = header[4]
    flags = header[5]
    off_pos = header[6]
    off_scores = header[7]
    off_prices = header[8]
    off_clusters = header[9]
    off_regions = header[10]
    off_neighbors = header[11]

    expected_size = 64 + 44 * n

    pos = np.frombuffer(raw_bytes, dtype="<f4", count=n*3, offset=off_pos).reshape((n, 3))
    scores = np.frombuffer(raw_bytes, dtype="<f4", count=n, offset=off_scores)
    prices = np.frombuffer(raw_bytes, dtype="<f4", count=n, offset=off_prices)
    clusters = np.frombuffer(raw_bytes, dtype="<u2", count=n, offset=off_clusters)
    regions = np.frombuffer(raw_bytes, dtype="<u2", count=n, offset=off_regions)
    neighbors = np.frombuffer(raw_bytes, dtype="<u4", count=n*5, offset=off_neighbors).reshape((n, 5))

    radii = np.linalg.norm(pos, axis=1)
    max_radius = float(np.max(radii))
    min_radius = float(np.min(radii))
    mean_radius = float(np.mean(radii))

    indices = np.arange(n, dtype=np.uint32)[:, None]
    self_loops = int(np.sum(neighbors == indices))

    sorted_neigh = np.sort(neighbors, axis=1)
    diffs = np.diff(sorted_neigh, axis=1)
    duplicate_rows = int(np.sum((diffs == 0).any(axis=1)))

    min_neigh = int(np.min(neighbors))
    max_neigh = int(np.max(neighbors))
    count_high_idx = int(np.sum(neighbors > 65535))
    pct_high_idx = (count_high_idx / neighbors.size) * 100.0

    print("--- EMPIRICAL AUDIT RESULTS ---")
    print(f"File Size: {size} bytes (Formula 64+44*{n} = {expected_size}) -> Diff: {size - expected_size}")
    print(f"Magic: 0x{magic:08X} (ASCII: {raw_bytes[:4].decode('ascii', errors='replace')})")
    print(f"Version: {version}")
    print(f"Record Count N: {n}")
    print(f"Cluster Count k: {k_clusters}")
    print(f"Neighbors Count k: {k_neighbors}")
    print(f"Flags: {flags}")
    print(f"Offset Positions: {off_pos} (div4: {off_pos % 4 == 0})")
    print(f"Offset Scores: {off_scores} (div4: {off_scores % 4 == 0})")
    print(f"Offset Prices: {off_prices} (div4: {off_prices % 4 == 0})")
    print(f"Offset Clusters: {off_clusters} (div2: {off_clusters % 2 == 0})")
    print(f"Offset Regions: {off_regions} (div2: {off_regions % 2 == 0})")
    print(f"Offset Neighbors: {off_neighbors} (div4: {off_neighbors % 4 == 0})")
    print(f"Max Radius: {max_radius:.8f} (<= 1.00001: {max_radius <= 1.00001})")
    print(f"Min Radius: {min_radius:.8f}")
    print(f"Mean Radius: {mean_radius:.8f}")
    print(f"Sensory Twins Self Loops: {self_loops}")
    print(f"Sensory Twins Duplicate Rows: {duplicate_rows}")
    print(f"Sensory Twins Min Index: {min_neigh}")
    print(f"Sensory Twins Max Index: {max_neigh}")
    print(f"Neighbors > 65535 Count: {count_high_idx} / {neighbors.size} ({pct_high_idx:.2f}%)")
    print(f"Scores Min/Max: {scores.min():.2f} / {scores.max():.2f}")
    print(f"Prices Min/Max: ${prices.min():.2f} / ${prices.max():.2f}")
    print(f"Cluster IDs Min/Max: {clusters.min()} / {clusters.max()}")
    print(f"Unique Clusters Count: {len(np.unique(clusters))}")
    print(f"Unique Regions Count: {len(np.unique(regions))}")

if __name__ == "__main__":
    main()
