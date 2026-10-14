"""
independent_adversarial_audit.py
Independent exhaustive adversarial audit of G6-M2 production artifacts.
Conducted by reviewer_g6_m2_2.
"""
import json
import os
import struct
import sys
from pathlib import Path
import numpy as np
import pandas as pd

BIN_PATH = Path("frontend/public/wine_data.bin")
META_PATH = Path("frontend/public/wine_meta.json")
CSV_PATH = Path("data/raw/winemag-data-130k-v2.csv")

def audit():
    print("=" * 70)
    print("STARTING INDEPENDENT ADVERSARIAL INTEGRITY & STRESS AUDIT")
    print("=" * 70)

    # 1. Exact Binary Size & Header
    bin_size = os.path.getsize(BIN_PATH)
    meta_size = os.path.getsize(META_PATH)
    print(f"Artifact sizes: bin = {bin_size:,} bytes ({bin_size/1e6:.2f} MB), json = {meta_size:,} bytes ({meta_size/1e6:.2f} MB)")
    
    assert bin_size == 5718788, f"Invariant violation: binary size {bin_size} != 5718788"
    
    buf = BIN_PATH.read_bytes()
    header_fields = struct.unpack("<IIIIIIIIIIIIIIII", buf[:64])
    magic, ver, n_recs, k_clust, k_neigh, flags = header_fields[:6]
    off_pos, off_sc, off_pr, off_cl, off_reg, off_nn = header_fields[6:12]
    reserved = header_fields[12:]

    assert magic == 0x454E4957, f"Bad magic: {hex(magic)}"
    assert ver == 1, f"Bad version: {ver}"
    assert n_recs == 129971, f"Bad record count: {n_recs}"
    assert k_clust == 10, f"Bad cluster count: {k_clust}"
    assert k_neigh == 5, f"Bad k_neighbors: {k_neigh}"
    assert flags == 0, f"Bad flags: {flags}"
    assert reserved == (0, 0, 0, 0), f"Bad reserved header bytes: {reserved}"
    print("[PASS] Header and byte size invariants verified.")

    # 2. Section offsets and alignments
    expected_offsets = {
        "positions": (64, 4),
        "scores": (64 + 12 * 129971, 4),
        "prices": (64 + 16 * 129971, 4),
        "clusters": (64 + 20 * 129971, 2),
        "regions": (64 + 22 * 129971, 2),
        "neighbors": (64 + 24 * 129971, 4),
    }
    actual_offsets = {
        "positions": off_pos,
        "scores": off_sc,
        "prices": off_pr,
        "clusters": off_cl,
        "regions": off_reg,
        "neighbors": off_nn,
    }
    for name, (exp_off, align) in expected_offsets.items():
        act_off = actual_offsets[name]
        assert act_off == exp_off, f"Offset mismatch for {name}: {act_off} != {exp_off}"
        assert act_off % align == 0, f"Alignment violation for {name}: offset {act_off} % {align} != 0"
    print("[PASS] All 6 section offsets and TypedArray alignments verified.")

    # 3. Exhaustive Array Auditing
    pos = np.frombuffer(buf, dtype="<f4", count=n_recs * 3, offset=off_pos).reshape((n_recs, 3))
    scores = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_sc)
    prices = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_pr)
    clusters = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_cl)
    regions = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_reg)
    neighbors = np.frombuffer(buf, dtype="<u4", count=n_recs * 5, offset=off_nn).reshape((n_recs, 5))

    # NaN / Inf checks
    assert not np.isnan(pos).any(), "Positions contain NaN!"
    assert not np.isinf(pos).any(), "Positions contain Inf!"
    assert not np.isnan(scores).any(), "Scores contain NaN!"
    assert not np.isnan(prices).any(), "Prices contain NaN!"
    assert not np.isinf(prices).any(), "Prices contain Inf!"

    # Numerical range checks
    assert scores.min() >= 80.0 and scores.max() <= 100.0, f"Scores out of bounds: [{scores.min()}, {scores.max()}]"
    assert prices.min() >= 4.0 and prices.max() <= 10000.0, f"Prices out of bounds: [{prices.min()}, {prices.max()}]"
    assert clusters.min() == 0 and clusters.max() == k_clust - 1, f"Clusters out of bounds: [{clusters.min()}, {clusters.max()}]"
    print(f"[PASS] Value ranges: Scores [{scores.min():.1f}, {scores.max():.1f}], Prices [${prices.min():.2f}, ${prices.max():.2f}], Clusters [0, {clusters.max()}].")

    # Coordinate Geometry: radii and centroids
    radii = np.linalg.norm(pos, axis=1)
    max_r = float(radii.max())
    mean_r = float(radii.mean())
    print(f"[PASS] Coordinates radii: min={radii.min():.4f}, mean={mean_r:.4f}, max={max_r:.4f} (must be <= 0.950001)")
    assert max_r <= 0.950001, f"Radius exceeded 0.95: {max_r}"

    # Origin centering per cluster
    for c in range(k_clust):
        c_mask = (clusters == c)
        c_mean = pos[c_mask].mean(axis=0)
        c_max_r = np.linalg.norm(pos[c_mask], axis=1).max()
        assert np.allclose(c_mean, [0.0, 0.0, 0.0], atol=1e-3), f"Cluster {c} not centered at origin: {c_mean}"
        assert c_max_r <= 0.950001, f"Cluster {c} radius exceeded 0.95: {c_max_r}"
    print("[PASS] All 10 clusters strictly centered at (0,0,0) and within 0.95 bounding sphere.")

    # 4. Exhaustive 100% Graph Topology Audit (Every single row, not just sample)
    print("Exhaustively checking all 129,971 neighbor rows for self-loops and distinctness...")
    assert neighbors.dtype == np.uint32, f"Neighbors wrong dtype: {neighbors.dtype}"
    assert neighbors.min() >= 0 and neighbors.max() < n_recs, f"Neighbor indices out of range [0, {n_recs}): min={neighbors.min()}, max={neighbors.max()}"
    
    # Self-loops check: ALL rows
    row_indices = np.arange(n_recs, dtype=np.uint32)[:, None]
    self_loop_mask = (neighbors == row_indices)
    self_loop_count = int(np.sum(self_loop_mask))
    assert self_loop_count == 0, f"CRITICAL: Found {self_loop_count} self-loops in nearest neighbors graph!"
    
    # Distinctness check: ALL rows (no duplicates in any row)
    # Sort along row axis and check diff == 0
    sorted_neighbors = np.sort(neighbors, axis=1)
    diffs = np.diff(sorted_neighbors, axis=1)
    dup_mask = (diffs == 0)
    dup_count = int(np.sum(dup_mask))
    assert dup_count == 0, f"CRITICAL: Found {dup_count} duplicate neighbor pairs within twin lists!"
    print(f"[PASS] Nearest neighbor graph: 0 self-loops across all 129,971 rows, 0 duplicate twins in all rows.")

    # 5. Metadata JSON & Sommelier Titles
    print("Auditing metadata JSON...")
    with open(META_PATH, "r", encoding="utf-8") as f:
        meta = json.load(f)

    assert meta["record_count"] == 129971
    assert meta["cluster_count"] == 10
    assert len(meta["clusters"]) == 10
    assert len(meta["wines"]) == 129971
    assert len(meta["regions"]) == 1614

    forbidden_legacy = [
        "structured red cherry reds", "crisp citrus & mineral whites",
        "bold", "opulent", "classic", "silky", "earthy", "rich", "lush"
    ]
    print("\nCluster Titles Inspection:")
    for c_obj in meta["clusters"]:
        c_id = c_obj["id"]
        c_name = c_obj["name"]
        c_cnt = c_obj["count"]
        c_pct = c_obj["percentage"]
        c_aromas = [a if isinstance(a, str) else a.get("term", "") for a in c_obj.get("aromas_top", [])]
        print(f"  Cluster {c_id:2d}: '{c_name}' | Count: {c_cnt:,} ({c_pct:.2%}) | Top Aromas: {c_aromas[:3]}")
        
        # Check against forbidden styles
        t_low = c_name.lower()
        for bad in forbidden_legacy:
            assert not t_low.startswith(bad), f"Legacy title violation: '{c_name}' starts with '{bad}'"
        assert "&" in c_name, f"Sensory title format violation: missing '&' in '{c_name}'"
        assert len(c_aromas) >= 3, f"Cluster {c_id} has fewer than 3 top aromas"

    # Cluster Viability
    counts = [c_obj["count"] for c_obj in meta["clusters"]]
    assert min(counts) >= 1000, f"Minimum cluster viability violated: {min(counts)} < 1000"
    assert max(counts) / n_recs <= 0.60, f"Maximum cluster share violated: {max(counts)/n_recs:.2%} > 60%"
    print(f"[PASS] Cluster viability guardrails: min_size={min(counts):,} (>= 1000), max_share={max(counts)/n_recs:.2%} (<= 60%).")

    # 6. Deep Cross-Consistency between Binary and JSON (10,000 random samples)
    print("\nAuditing cross-consistency across 10,000 random indices...")
    np.random.seed(42)
    sample_indices = np.random.choice(n_recs, size=10000, replace=False)
    for idx in sample_indices:
        w = meta["wines"][idx]
        assert w["points"] == int(scores[idx]), f"Score mismatch at {idx}: {w['points']} != {scores[idx]}"
        assert abs(w["price"] - float(prices[idx])) < 0.01, f"Price mismatch at {idx}: {w['price']} != {prices[idx]}"
        assert w["cluster_id"] == int(clusters[idx]), f"Cluster mismatch at {idx}: {w['cluster_id']} != {clusters[idx]}"
        assert w["region_id"] == int(regions[idx]), f"Region mismatch at {idx}: {w['region_id']} != {regions[idx]}"
    print("[PASS] Cross-consistency verified for 10,000 randomly sampled records.")

    # 7. Check Wine Metadata Fields
    print("Auditing wine record structure and aroma tagging...")
    has_aromas = 0
    for i in range(1000):
        w = meta["wines"][i]
        assert "id" in w and "title" in w and "variety" in w and "winery" in w and "region_id" in w
        if w.get("aroma_tags"):
            has_aromas += 1
    print(f"Sample 1,000 wines: {has_aromas}/1000 have non-empty aroma_tags.")
    assert has_aromas > 700, f"Expected >70% wines with aroma tags, got {has_aromas}/1000"

    print("=" * 70)
    print("INDEPENDENT ADVERSARIAL INTEGRITY AUDIT COMPLETE: ALL CHECKS PASSED")
    print("=" * 70)

if __name__ == "__main__":
    audit()
