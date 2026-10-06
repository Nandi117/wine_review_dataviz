"""
Empirical verification script for Milestone 2 binary output and invariants.
Executed by Challenger M2-1 (Gen 2).
"""

import json
import os
import struct
import sys
from pathlib import Path
import numpy as np

def run_empirical_verification():
    bin_path = Path("frontend/public/wine_data.bin")
    json_path = Path("frontend/public/wine_meta.json")

    print("=" * 70)
    print("CHALLENGER M2-1 EMPIRICAL VERIFICATION REPORT")
    print("=" * 70)

    # 1. Existence and File Size Check
    assert bin_path.exists(), f"ERROR: Binary file does not exist at {bin_path}"
    actual_bin_size = bin_path.stat().st_size
    expected_bin_size = 64 + 44 * 129971
    print(f"[CHECK 1] Binary File Size:")
    print(f"  Path: {bin_path}")
    print(f"  Actual size:   {actual_bin_size:,} bytes ({actual_bin_size} bytes)")
    print(f"  Expected size: {expected_bin_size:,} bytes ({expected_bin_size} bytes)")
    size_match = actual_bin_size == expected_bin_size
    print(f"  Match: {size_match}")
    assert size_match, f"File size mismatch: {actual_bin_size} != {expected_bin_size}"

    # Read binary buffer
    buf = bin_path.read_bytes()
    assert len(buf) == actual_bin_size

    # 2. Header Invariants Check
    print("\n[CHECK 2] Header Invariants (64 bytes):")
    header_fields = struct.unpack("<IIIIIIIIIIIIIIII", buf[:64])
    magic = header_fields[0]
    version = header_fields[1]
    record_count = header_fields[2]
    cluster_count = header_fields[3]
    k_neighbors = header_fields[4]
    flags = header_fields[5]
    off_positions = header_fields[6]
    off_scores = header_fields[7]
    off_prices = header_fields[8]
    off_clusters = header_fields[9]
    off_regions = header_fields[10]
    off_neighbors = header_fields[11]
    reserved = header_fields[12:16]

    print(f"  Magic:         0x{magic:08X} (expected 0x454E4957 / 'WINE') -> {magic == 0x454E4957}")
    print(f"  Version:       {version} (expected 1) -> {version == 1}")
    print(f"  Record count:  {record_count:,} (expected 129,971) -> {record_count == 129971}")
    print(f"  Cluster count: {cluster_count} (valid range [8, 20]) -> {8 <= cluster_count <= 20}")
    print(f"  Neighbors count: {k_neighbors} (expected 5) -> {k_neighbors == 5}")
    print(f"  Flags:         {flags} (expected 0) -> {flags == 0}")
    print(f"  Reserved:      {reserved} (expected all 0) -> {all(r == 0 for r in reserved)}")

    assert magic == 0x454E4957, f"Invalid magic: {hex(magic)}"
    assert version == 1, f"Invalid version: {version}"
    assert record_count == 129971, f"Invalid record count: {record_count}"
    assert 8 <= cluster_count <= 20, f"Invalid cluster count: {cluster_count}"
    assert k_neighbors == 5, f"Invalid k_neighbors: {k_neighbors}"
    assert flags == 0, f"Invalid flags: {flags}"
    assert all(r == 0 for r in reserved), f"Reserved fields non-zero: {reserved}"

    # 3. Offsets Divisibility and Alignments
    print("\n[CHECK 3] Section Offsets & Alignments:")
    offsets = {
        "positions": off_positions,
        "scores": off_scores,
        "prices": off_prices,
        "clusters": off_clusters,
        "regions": off_regions,
        "neighbors": off_neighbors,
    }
    for name, off in offsets.items():
        div4 = (off % 4 == 0)
        div2 = (off % 2 == 0)
        print(f"  Section {name:10s}: offset = {off:8d} (0x{off:06X}), div4 = {div4}, div2 = {div2}")

    # 4. Positions Array Check
    print("\n[CHECK 4] Positions Coordinates (129,971 x 3 Float32Array):")
    positions = np.frombuffer(buf, dtype="<f4", count=record_count * 3, offset=off_positions).reshape((record_count, 3))
    print(f"  Shape: {positions.shape}, Dtype: {positions.dtype}")
    has_nan_pos = np.isnan(positions).any()
    has_inf_pos = np.isinf(positions).any()
    print(f"  Contains NaN: {has_nan_pos}")
    print(f"  Contains Inf: {has_inf_pos}")
    assert not has_nan_pos, "Positions contains NaN!"
    assert not has_inf_pos, "Positions contains Inf!"

    # Calculate radii
    radii = np.linalg.norm(positions, axis=1)
    min_radius = float(np.min(radii))
    max_radius = float(np.max(radii))
    mean_radius = float(np.mean(radii))
    median_radius = float(np.median(radii))
    print(f"  Min radius:    {min_radius:.6f}")
    print(f"  Max radius:    {max_radius:.6f}")
    print(f"  Mean radius:   {mean_radius:.6f}")
    print(f"  Median radius: {median_radius:.6f}")

    # Tolerance check: r <= 1.00001
    tolerance = 1.00001
    within_tol = (radii <= tolerance).all()
    strict_within_unit = (radii <= 1.0).all()
    count_exceeding_unit = int(np.sum(radii > 1.0))
    count_exceeding_tol = int(np.sum(radii > tolerance))
    print(f"  All r <= 1.00001: {within_tol} (count > 1.00001: {count_exceeding_tol})")
    print(f"  All r <= 1.00000: {strict_within_unit} (count > 1.0: {count_exceeding_unit})")
    assert within_tol, f"Coordinates exceed tolerance {tolerance}! Max radius = {max_radius}"

    # Bounding box
    min_xyz = np.min(positions, axis=0)
    max_xyz = np.max(positions, axis=0)
    print(f"  Bounding box X: [{min_xyz[0]:.4f}, {max_xyz[0]:.4f}]")
    print(f"  Bounding box Y: [{min_xyz[1]:.4f}, {max_xyz[1]:.4f}]")
    print(f"  Bounding box Z: [{min_xyz[2]:.4f}, {max_xyz[2]:.4f}]")

    # 5. Scores Array Check
    print("\n[CHECK 5] Scores Array (129,971 Float32Array):")
    scores = np.frombuffer(buf, dtype="<f4", count=record_count, offset=off_scores)
    print(f"  Shape: {scores.shape}, Dtype: {scores.dtype}")
    has_nan_scores = np.isnan(scores).any()
    has_inf_scores = np.isinf(scores).any()
    print(f"  Contains NaN: {has_nan_scores}")
    print(f"  Contains Inf: {has_inf_scores}")
    assert not has_nan_scores, "Scores contains NaN!"
    assert not has_inf_scores, "Scores contains Inf!"

    min_score = float(np.min(scores))
    max_score = float(np.max(scores))
    mean_score = float(np.mean(scores))
    median_score = float(np.median(scores))
    print(f"  Min score:    {min_score:.2f}")
    print(f"  Max score:    {max_score:.2f}")
    print(f"  Mean score:   {mean_score:.2f}")
    print(f"  Median score: {median_score:.2f}")
    print(f"  Scores in [80, 100]: {(scores >= 80.0).all() and (scores <= 100.0).all()}")
    assert min_score >= 80.0, f"Score below 80: {min_score}"
    assert max_score <= 100.0, f"Score above 100: {max_score}"

    count_92_plus = int(np.sum(scores >= 92.0))
    print(f"  Scores >= 92 (Bloom threshold): {count_92_plus:,} ({count_92_plus / record_count * 100:.2f}%)")

    # 6. Prices Array Check
    print("\n[CHECK 6] Prices Array (129,971 Float32Array):")
    prices = np.frombuffer(buf, dtype="<f4", count=record_count, offset=off_prices)
    print(f"  Shape: {prices.shape}, Dtype: {prices.dtype}")
    has_nan_prices = np.isnan(prices).any()
    has_inf_prices = np.isinf(prices).any()
    print(f"  Contains NaN: {has_nan_prices}")
    print(f"  Contains Inf: {has_inf_prices}")
    assert not has_nan_prices, "Prices contains NaN!"
    assert not has_inf_prices, "Prices contains Inf!"

    min_price = float(np.min(prices))
    max_price = float(np.max(prices))
    mean_price = float(np.mean(prices))
    median_price = float(np.median(prices))
    print(f"  Min price:    ${min_price:.2f}")
    print(f"  Max price:    ${max_price:.2f}")
    print(f"  Mean price:   ${mean_price:.2f}")
    print(f"  Median price: ${median_price:.2f}")
    print(f"  All prices > 0: {(prices > 0.0).all()}")
    assert min_price > 0.0, f"Price <= 0 found: {min_price}"

    # 7. Cluster IDs Check
    print("\n[CHECK 7] Cluster IDs Array (129,971 Uint16Array):")
    cluster_ids = np.frombuffer(buf, dtype="<u2", count=record_count, offset=off_clusters)
    print(f"  Shape: {cluster_ids.shape}, Dtype: {cluster_ids.dtype}")
    min_cid = int(np.min(cluster_ids))
    max_cid = int(np.max(cluster_ids))
    print(f"  Min cluster ID: {min_cid}")
    print(f"  Max cluster ID: {max_cid}")
    assert 0 <= min_cid, f"Cluster ID < 0: {min_cid}"
    assert max_cid < cluster_count, f"Cluster ID >= cluster_count: {max_cid} >= {cluster_count}"
    unique_cids, counts_cids = np.unique(cluster_ids, return_counts=True)
    print(f"  Cluster distribution ({len(unique_cids)} clusters):")
    for cid, cnt in zip(unique_cids, counts_cids):
        print(f"    Cluster {cid:2d}: {cnt:6d} wines ({cnt / record_count * 100:.2f}%)")

    # 8. Region IDs Check
    print("\n[CHECK 8] Region IDs Array (129,971 Uint16Array):")
    region_ids = np.frombuffer(buf, dtype="<u2", count=record_count, offset=off_regions)
    print(f"  Shape: {region_ids.shape}, Dtype: {region_ids.dtype}")
    min_rid = int(np.min(region_ids))
    max_rid = int(np.max(region_ids))
    unique_rids = np.unique(region_ids)
    print(f"  Min region ID:    {min_rid}")
    print(f"  Max region ID:    {max_rid}")
    print(f"  Unique region IDs: {len(unique_rids)}")
    assert min_rid >= 0

    # 9. Neighbors Array (Sensory Twins) Check
    print("\n[CHECK 9] Neighbors Array (129,971 x 5 Uint32Array):")
    neighbors = np.frombuffer(buf, dtype="<u4", count=record_count * 5, offset=off_neighbors).reshape((record_count, 5))
    print(f"  Shape: {neighbors.shape}, Dtype: {neighbors.dtype}")
    assert str(neighbors.dtype) == "uint32", f"Invalid dtype: {neighbors.dtype}"

    # Self-loops check: for all i, m: n_{i, m} != i
    indices = np.arange(record_count, dtype=np.uint32)[:, np.newaxis]
    self_loops_mask = (neighbors == indices)
    self_loops_count = int(np.sum(self_loops_mask))
    print(f"  Zero self-loops: {self_loops_count == 0} (found {self_loops_count})")
    assert self_loops_count == 0, f"Found {self_loops_count} self-loops!"

    # Distinctness check: |set(n_{i, 0..4})| == 5
    # For each row, sort and check adjacent duplicates
    sorted_neighbors = np.sort(neighbors, axis=1)
    diffs = np.diff(sorted_neighbors, axis=1)
    duplicate_rows = int(np.sum((diffs == 0).any(axis=1)))
    print(f"  Distinctness (5 unique per row): {duplicate_rows == 0} (duplicate rows: {duplicate_rows})")
    assert duplicate_rows == 0, f"Found {duplicate_rows} rows with duplicate neighbors!"

    # In-bounds check: 0 <= n_{i, m} < 129,971
    min_neighbor = int(np.min(neighbors))
    max_neighbor = int(np.max(neighbors))
    in_bounds = (min_neighbor >= 0) and (max_neighbor < record_count)
    print(f"  In-bounds [0, {record_count-1}]: {in_bounds} (min={min_neighbor}, max={max_neighbor})")
    assert in_bounds, f"Neighbor indices out of bounds: [{min_neighbor}, {max_neighbor}]"

    # Graph connectivity and reciprocity analysis
    print("\n[CHECK 10] Graph Topology & Reciprocity Analysis:")
    # Count in-degrees
    unique_target, in_degree_counts = np.unique(neighbors, return_counts=True)
    all_in_degrees = np.zeros(record_count, dtype=int)
    all_in_degrees[unique_target] = in_degree_counts
    zero_in_degree = int(np.sum(all_in_degrees == 0))
    min_in_deg = int(np.min(all_in_degrees))
    max_in_deg = int(np.max(all_in_degrees))
    mean_in_deg = float(np.mean(all_in_degrees))
    median_in_deg = float(np.median(all_in_degrees))
    print(f"  In-degrees: min={min_in_deg}, max={max_in_deg}, mean={mean_in_deg:.2f}, median={median_in_deg}")
    print(f"  Nodes with 0 in-degree: {zero_in_degree} ({zero_in_degree / record_count * 100:.2f}%)")

    # Sample reciprocity check on first 10,000 nodes
    sample_size = 10000
    reciprocal_edges = 0
    total_edges = sample_size * 5
    for i in range(sample_size):
        for m in range(5):
            target = neighbors[i, m]
            if i in neighbors[target]:
                reciprocal_edges += 1
    print(f"  Reciprocity rate (sample of {sample_size:,} nodes): {reciprocal_edges / total_edges * 100:.2f}%")

    # 11. Companion JSON Metadata Verification
    print("\n[CHECK 11] Companion Metadata JSON Verification:")
    assert json_path.exists(), f"ERROR: JSON metadata does not exist at {json_path}"
    actual_json_size = json_path.stat().st_size
    print(f"  Path: {json_path}")
    print(f"  Size: {actual_json_size:,} bytes ({actual_json_size / (1024*1024):.2f} MB)")

    with open(json_path, "r", encoding="utf-8") as jf:
        meta = json.load(jf)

    for rk in ["version", "record_count", "cluster_count", "clusters", "regions", "wines"]:
        assert rk in meta, f"Missing root key: {rk}"

    print(f"  JSON version:      {meta['version']}")
    print(f"  JSON record_count: {meta['record_count']:,}")
    print(f"  JSON cluster_count:{meta['cluster_count']}")
    print(f"  JSON clusters len: {len(meta['clusters'])}")
    print(f"  JSON regions len:  {len(meta['regions'])}")
    print(f"  JSON wines len:    {len(meta['wines']):,}")

    assert meta["record_count"] == record_count
    assert meta["cluster_count"] == cluster_count
    assert len(meta["clusters"]) == cluster_count
    assert len(meta["regions"]) == len(unique_rids)
    assert len(meta["wines"]) == record_count

    # Check alignment between .bin and .json for sampled items
    print("\n[CHECK 12] Cross-Validation between .bin and .json:")
    sample_indices = [0, 1, 42, 100, 1000, 50000, 100000, 129970]
    for idx in sample_indices:
        wine_meta = meta["wines"][idx]
        assert wine_meta["id"] == idx, f"ID mismatch: {wine_meta['id']} != {idx}"
        assert abs(wine_meta["points"] - scores[idx]) < 1e-4, f"Points mismatch: {wine_meta['points']} != {scores[idx]}"
        assert abs(wine_meta["price"] - prices[idx]) < 0.01, f"Price mismatch: {wine_meta['price']} != {prices[idx]}"
        assert wine_meta["cluster_id"] == cluster_ids[idx], f"Cluster ID mismatch at {idx}"
        assert wine_meta["region_id"] == region_ids[idx], f"Region ID mismatch at {idx}"
    print(f"  Cross-validation passed across indices {sample_indices}!")

    print("\n" + "=" * 70)
    print("ALL EMPIRICAL ASSERTIONS PASSED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    run_empirical_verification()
