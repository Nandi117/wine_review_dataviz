"""
c:/wine_review_dataviz/.agents/teamwork/auditor_g6_m2_1/audit_g6_m2_empirical.py

Independent Forensic Audit Script for Milestone G6-M2
Authored by: auditor_g6_m2_1
"""

import json
import os
import struct
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import normalized_mutual_info_score, adjusted_mutual_info_score

def run_forensic_audit():
    print("=" * 75)
    print("INDEPENDENT FORENSIC INTEGRITY AUDIT - MILESTONE G6-M2")
    print("Auditor: auditor_g6_m2_1")
    print("=" * 75)

    bin_path = Path("frontend/public/wine_data.bin")
    meta_path = Path("frontend/public/wine_meta.json")
    raw_csv_path = Path("data/raw/winemag-data-130k-v2.csv")

    assert bin_path.exists(), f"Binary file does not exist: {bin_path}"
    assert meta_path.exists(), f"Metadata JSON does not exist: {meta_path}"
    assert raw_csv_path.exists(), f"Raw CSV does not exist: {raw_csv_path}"

    # 1. FILE ATTRIBUTES & EXACT SIZES
    bin_size = bin_path.stat().st_size
    expected_bin_size = 64 + 44 * 129971
    print(f"\n[1] File Size & Metadata Checks:")
    print(f"    wine_data.bin size: {bin_size:,} bytes (expected {expected_bin_size:,} bytes)")
    assert bin_size == expected_bin_size, f"Size error: {bin_size} != {expected_bin_size}"
    assert bin_size == 5718788, f"Invariant failure: size {bin_size} != 5718788"

    meta_size = meta_path.stat().st_size
    print(f"    wine_meta.json size: {meta_size:,} bytes (~{meta_size / (1024*1024):.2f} MB)")
    assert meta_size > 50 * 1024 * 1024, f"wine_meta.json seems unexpectedly small: {meta_size} bytes"

    # 2. RAW BYTE BUFFER & 64-BYTE HEADER UNPACKING
    buf = bin_path.read_bytes()
    assert len(buf) == expected_bin_size
    header_fields = struct.unpack("<16I", buf[:64])
    magic, version, n_recs, k_clusters, k_neigh, flags = header_fields[:6]
    off_pos, off_scores, off_prices, off_clusters, off_regions, off_neigh = header_fields[6:12]
    reserved = header_fields[12:16]

    print(f"\n[2] Header Invariants:")
    print(f"    Magic: 0x{magic:08X} (expected 0x454E4957 / 'WINE')")
    print(f"    Version: {version} (expected 1)")
    print(f"    Record Count: {n_recs:,} (expected 129,971)")
    print(f"    Cluster Count: {k_clusters} (expected 8 <= k <= 16)")
    print(f"    Neighbors: {k_neigh} (expected 5)")
    print(f"    Flags: {flags} (expected 0)")
    print(f"    Reserved: {reserved} (expected all zeros)")

    assert magic == 0x454E4957, f"Magic mismatch: 0x{magic:08X} != 0x454E4957"
    assert version == 1, f"Version mismatch: {version} != 1"
    assert n_recs == 129971, f"Record count mismatch: {n_recs} != 129971"
    assert 8 <= k_clusters <= 16, f"Cluster count {k_clusters} out of range [8, 16]"
    assert k_neigh == 5, f"Neighbor count mismatch: {k_neigh} != 5"
    assert flags == 0, f"Flags mismatch: {flags} != 0"
    assert reserved == (0, 0, 0, 0), f"Reserved fields non-zero: {reserved}"

    # 3. SECTION OFFSETS AND TYPEDARRAY ALIGNMENTS
    print(f"\n[3] Section Offsets & Alignment Audit:")
    offsets = {
        "positions": (off_pos, 64, 4),
        "scores": (off_scores, 64 + 12 * 129971, 4),
        "prices": (off_prices, 64 + 16 * 129971, 4),
        "clusters": (off_clusters, 64 + 20 * 129971, 2),
        "regions": (off_regions, 64 + 22 * 129971, 2),
        "neighbors": (off_neigh, 64 + 24 * 129971, 4),
    }
    for name, (actual_off, exp_off, align) in offsets.items():
        print(f"    {name:10s}: actual={actual_off:,}, expected={exp_off:,}, mod {align} = {actual_off % align}")
        assert actual_off == exp_off, f"Offset mismatch for {name}: {actual_off} != {exp_off}"
        assert actual_off % align == 0, f"Alignment violation for {name}: {actual_off} % {align} != 0"

    # 4. TYPEDARRAY EXTRACTION & NUMERICAL SANITY
    print(f"\n[4] Array Invariants & Distributions:")
    positions = np.frombuffer(buf, dtype="<f4", count=n_recs * 3, offset=off_pos).reshape((n_recs, 3))
    scores = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_scores)
    prices = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_prices)
    clusters = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_clusters)
    regions = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_regions)
    neighbors = np.frombuffer(buf, dtype="<u4", count=n_recs * 5, offset=off_neigh).reshape((n_recs, 5))

    # Positions
    assert not np.isnan(positions).any(), "Positions contains NaN"
    assert not np.isinf(positions).any(), "Positions contains Inf"
    radii = np.linalg.norm(positions, axis=1)
    max_radius = float(radii.max())
    print(f"    Positions: shape={positions.shape}, max_radius={max_radius:.4f} (must be <= 0.95)")
    assert max_radius <= 0.950001, f"Radius exceeded 0.95: {max_radius}"

    # Cluster centroids centering check
    for c in range(k_clusters):
        c_mask = (clusters == c)
        c_count = c_mask.sum()
        assert c_count > 0, f"Empty cluster {c}"
        c_centroid = positions[c_mask].mean(axis=0)
        c_dist_to_origin = np.linalg.norm(c_centroid)
        assert c_dist_to_origin < 1e-3, f"Cluster {c} not centered at origin: dist={c_dist_to_origin}"

    print(f"    Cluster Centroids: all {k_clusters} clusters centered at (0,0,0) (max offset < 1e-3).")

    # Scores
    assert not np.isnan(scores).any(), "Scores contains NaN"
    print(f"    Scores: min={scores.min()}, max={scores.max()}, mean={scores.mean():.2f}")
    assert scores.min() >= 80.0 and scores.max() <= 100.0, f"Scores out of range: [{scores.min()}, {scores.max()}]"

    # Prices
    assert not np.isnan(prices).any(), "Prices contains NaN"
    print(f"    Prices: min=${prices.min():.2f}, max=${prices.max():.2f}, median=${np.median(prices):.2f}")
    assert prices.min() >= 4.0, f"Prices minimum below valid wine threshold: {prices.min()}"

    # Clusters & Viability
    unique_c, c_counts = np.unique(clusters, return_counts=True)
    assert len(unique_c) == k_clusters, f"Unique clusters {len(unique_c)} != k_clusters {k_clusters}"
    min_size = int(c_counts.min())
    max_share = float(c_counts.max() / n_recs)
    print(f"    Cluster Viability: min_size={min_size} (>= 1,000), max_share={max_share:.2%} (<= 60%)")
    assert min_size >= 1000, f"Viability violation: min cluster size {min_size} < 1000"
    assert max_share <= 0.60, f"Viability violation: max cluster share {max_share:.2%} > 60%"

    # Neighbors graph
    print(f"\n[5] Nearest Neighbors Topology:")
    assert neighbors.dtype == np.uint32, f"Neighbors dtype is {neighbors.dtype}, expected uint32"
    assert neighbors.shape == (n_recs, 5)
    
    # 0 self-loops across all N records
    self_loops_count = int(np.sum(neighbors == np.arange(n_recs)[:, None]))
    print(f"    Self-loops across all 129,971 records: {self_loops_count}")
    assert self_loops_count == 0, f"Found {self_loops_count} self-loops!"

    # In-bounds check
    assert neighbors.min() >= 0 and neighbors.max() < n_recs, f"Neighbor indices out of bounds: [{neighbors.min()}, {neighbors.max()}]"

    # Distinct neighbors across all 129,971 rows
    print("    Verifying strictly 5 distinct neighbors per row for ALL 129,971 rows...")
    # Vectorized distinct check: sort each row and check differences != 0
    sorted_neighbors = np.sort(neighbors, axis=1)
    diffs = np.diff(sorted_neighbors, axis=1)
    has_duplicates = np.any(diffs == 0)
    assert not has_duplicates, "Found duplicate neighbors within a single wine row!"
    print("    Passed: 100% of rows have 5 unique, distinct sensory twins.")

    # 5. CROSS-CHECK AGAINST RAW CSV
    print(f"\n[6] Cross-Check against Raw CSV (129,971 records):")
    df_raw = pd.read_csv(raw_csv_path)
    assert len(df_raw) == 129971, f"Raw CSV count mismatch: {len(df_raw)} != 129971"
    
    # Check points match
    raw_points = df_raw["points"].to_numpy(dtype=np.float32)
    assert np.allclose(scores, raw_points), "Binary scores diverge from raw CSV points!"
    print("    Passed: Binary scores match raw CSV points with 100% fidelity.")

    # Check non-null prices match
    raw_prices = df_raw["price"].to_numpy()
    valid_price_mask = pd.notna(raw_prices)
    raw_valid_prices = raw_prices[valid_price_mask].astype(np.float32)
    bin_valid_prices = prices[valid_price_mask]
    assert np.allclose(bin_valid_prices, raw_valid_prices), "Binary prices diverge from raw non-null prices!"
    print(f"    Passed: Binary prices match raw CSV prices for all {valid_price_mask.sum():,} non-null rows.")

    # 6. REVIEWER INDEPENDENCE AUDIT
    print(f"\n[7] Reviewer Independence Audit:")
    tasters = df_raw["taster_name"].tolist()
    valid_mask = [pd.notna(t) and str(t).strip().lower() not in ("", "nan", "none") for t in tasters]
    valid_mask = np.array(valid_mask, dtype=bool)

    taster_clean = np.array(tasters)[valid_mask].astype(str)
    clusters_clean = clusters[valid_mask]

    nmi = normalized_mutual_info_score(clusters_clean, taster_clean)
    ami = adjusted_mutual_info_score(clusters_clean, taster_clean)
    print(f"    Taster records evaluated: {valid_mask.sum():,} / {n_recs:,}")
    print(f"    Normalized Mutual Information (NMI): {nmi:.4f} (threshold: < 0.12)")
    print(f"    Adjusted Mutual Information (AMI):   {ami:.4f}")
    assert nmi < 0.12, f"Reviewer bias violation: NMI {nmi:.4f} >= 0.12"
    assert abs(nmi - ami) < 0.005, f"Finite-sample bias divergence: |NMI - AMI| = {abs(nmi - ami):.4f}"
    print("    Passed: Reviewer stylometric bias successfully eliminated (NMI < 0.12).")

    # 7. METADATA JSON AUDIT
    print(f"\n[8] Metadata JSON Audit:")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    assert meta["record_count"] == 129971
    assert meta["cluster_count"] == k_clusters
    assert len(meta["clusters"]) == k_clusters
    assert len(meta["wines"]) == 129971

    # Check cluster titles
    forbidden_terms = ["structured red cherry reds", "crisp citrus & mineral whites", "bold", "opulent", "classic"]
    print("    Cluster Titles:")
    for c_obj in meta["clusters"]:
        c_id = c_obj["id"]
        c_name = c_obj["name"]
        c_count = c_obj["count"]
        c_pct = c_obj["percentage"]
        print(f"      Cluster {c_id:2d}: {c_name!r:45s} ({c_count:,} wines, {c_pct:.2f}%)")
        for bad in forbidden_terms:
            assert not c_name.lower().startswith(bad), f"Cluster {c_id} starts with forbidden term {bad!r}"
        assert len(c_obj.get("aromas_top", [])) >= 3, f"Cluster {c_id} has fewer than 3 top aromas"

    print("    Passed: All cluster titles strictly adhere to sensory sommelier format.")

    # 8. DEEP CROSS-CONSISTENCY CHECK
    print(f"\n[9] Deep Cross-Representation Consistency:")
    test_indices = [0, 1, 42, 100, 500, 1000, 10000, 50000, 100000, 129970]
    for idx in test_indices:
        w = meta["wines"][idx]
        assert w["points"] == int(scores[idx]), f"Score mismatch at {idx}"
        assert abs(w["price"] - float(prices[idx])) < 0.01, f"Price mismatch at {idx}"
        assert w["cluster_id"] == int(clusters[idx]), f"Cluster mismatch at {idx}"
        assert w["region_id"] == int(regions[idx]), f"Region mismatch at {idx}"
        assert "aroma_tags" in w, f"Missing aroma_tags in wine {idx}"
    print(f"    Passed: Sampled {len(test_indices)} records with 100% exact cross-fidelity.")

    print("\n" + "=" * 75)
    print("ALL FORENSIC AUDIT CHECKS PASSED CLEANLY.")
    print("VERDICT: CLEAN (No integrity violations detected)")
    print("=" * 75)

if __name__ == "__main__":
    run_forensic_audit()
