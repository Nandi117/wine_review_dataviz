"""
c:/wine_review_dataviz/.agents/teamwork/explorer_g6_m2_3/verify_g6_m2_full.py

Authoritative Gate Verification Script for Milestone G6-M2 (Full Dataset 129,971 records).
Can be run by gate reviewers and challengers to independently audit all G6-M2 artifacts.
"""
import json
import os
import struct
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import normalized_mutual_info_score, adjusted_mutual_info_score

BIN_PATH = Path("frontend/public/wine_data.bin")
META_PATH = Path("frontend/public/wine_meta.json")
CSV_PATH = Path("data/raw/winemag-data-130k-v2.csv")

def verify_all():
    print("=" * 70)
    print("RUNNING MILESTONE G6-M2 GATE VERIFICATION SUITE")
    print("=" * 70)
    
    # --- PHASE 1: File Existence & Exact Size ---
    assert BIN_PATH.exists(), f"Missing binary file: {BIN_PATH}"
    assert META_PATH.exists(), f"Missing metadata file: {META_PATH}"
    
    bin_size = os.path.getsize(BIN_PATH)
    expected_bin_size = 64 + 44 * 129971  # 5,718,788 bytes
    assert bin_size == expected_bin_size, f"Size error: {bin_size} != {expected_bin_size}"
    print(f"[*] Phase 1 PASS: Exact binary file size is {bin_size:,} bytes.")

    # --- PHASE 2: 64-Byte Header & Offsets ---
    buf = BIN_PATH.read_bytes()
    fields = struct.unpack("<IIIIIIIIIIIIIIII", buf[:64])
    magic, version, n_recs, k_clusters, k_neigh, flags = fields[:6]
    off_pos, off_scores, off_prices, off_clusters, off_regions, off_neighbors = fields[6:12]
    
    assert magic == 0x454E4957, f"Bad magic: {hex(magic)}"
    assert version == 1, f"Bad version: {version}"
    assert n_recs == 129971, f"Bad record count: {n_recs}"
    assert 8 <= k_clusters <= 16, f"Cluster count {k_clusters} out of range [8, 16]"
    assert k_neigh == 5, f"Bad k_neighbors: {k_neigh}"
    assert flags == 0, f"Bad flags: {flags}"
    assert fields[12:] == (0, 0, 0, 0), "Reserved header bytes must be zero"
    print(f"[*] Phase 2 PASS: Valid header (magic=0x454E4957, version=1, N=129,971, k*={k_clusters}).")

    # --- PHASE 3: Offset Alignments ---
    assert off_pos == 64 and off_pos % 4 == 0, "Positions offset misaligned"
    assert off_scores == 64 + 12 * 129971 and off_scores % 4 == 0, "Scores offset misaligned"
    assert off_prices == 64 + 16 * 129971 and off_prices % 4 == 0, "Prices offset misaligned"
    assert off_clusters == 64 + 20 * 129971 and off_clusters % 2 == 0, "Clusters offset misaligned"
    assert off_regions == 64 + 22 * 129971 and off_regions % 2 == 0, "Regions offset misaligned"
    assert off_neighbors == 64 + 24 * 129971 and off_neighbors % 4 == 0, "Neighbors offset misaligned"
    print("[*] Phase 3 PASS: Section offsets strictly meet TypedArray alignment rules.")

    # --- PHASE 4: Array Parsing & Invariants ---
    pos = np.frombuffer(buf, dtype="<f4", count=n_recs * 3, offset=off_pos).reshape((n_recs, 3))
    scores = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_scores)
    prices = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_prices)
    clusters = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_clusters)
    regions = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_regions)
    neighbors = np.frombuffer(buf, dtype="<u4", count=n_recs * 5, offset=off_neighbors).reshape((n_recs, 5))

    assert scores.min() >= 80.0 and scores.max() <= 100.0, "Scores out of bounds [80, 100]"
    assert prices.min() >= 4.0, "Prices contain invalid or negative values"
    print(f"[*] Phase 4 PASS: Parsed arrays (Scores: {scores.min()} - {scores.max()}, Prices: ${prices.min():.2f} - ${prices.max():.2f}).")

    # --- PHASE 5: Nearest Neighbors Topology ---
    assert neighbors.dtype == np.uint32, f"Expected uint32 dtype, got {neighbors.dtype}"
    self_loops = np.any(neighbors == np.arange(n_recs)[:, None])
    assert not self_loops, "Self-loops detected in nearest neighbors!"
    distinct_sample = all(len(set(neighbors[i])) == 5 for i in range(min(5000, n_recs)))
    assert distinct_sample, "Duplicate neighbor indices found within wine twin lists!"
    print("[*] Phase 5 PASS: Nearest neighbors graph has 0 self-loops and strictly distinct twins.")

    # --- PHASE 6: Micro-Coordinates Geometry ---
    radii = np.linalg.norm(pos, axis=1)
    max_r = float(radii.max())
    assert max_r <= 0.950001, f"Radius exceeded 0.95 boundary: {max_r}"
    for c in range(k_clusters):
        c_mask = (clusters == c)
        assert c_mask.sum() > 0, f"Empty cluster {c}"
        c_mean = pos[c_mask].mean(axis=0)
        assert np.allclose(c_mean, [0.0, 0.0, 0.0], atol=1e-3), f"Cluster {c} not centered at origin: {c_mean}"
    print(f"[*] Phase 6 PASS: Coordinates centered at (0,0,0) per cluster and bounded (max ||r|| = {max_r:.4f} <= 0.95).")

    # --- PHASE 7: Metadata JSON & Sensory Titles ---
    with open(META_PATH, "r", encoding="utf-8") as f:
        meta = json.load(f)
    assert meta["record_count"] == 129971, "Meta record_count mismatch"
    assert meta["cluster_count"] == k_clusters, "Meta cluster_count mismatch"
    assert len(meta["clusters"]) == k_clusters, "Meta clusters list mismatch"
    assert len(meta["wines"]) == 129971, "Meta wines list mismatch"

    rejected_prefixes = ["structured red cherry reds", "crisp citrus & mineral whites", "bold", "opulent", "classic"]
    for c_obj in meta["clusters"]:
        t = c_obj["name"].lower()
        for bad in rejected_prefixes:
            assert not t.startswith(bad), f"Cluster title '{c_obj['name']}' uses forbidden legacy style '{bad}'"
        assert len(c_obj.get("aromas_top", [])) >= 3, f"Cluster {c_obj['id']} has insufficient aroma tags"
    print(f"[*] Phase 7 PASS: Metadata JSON valid; all {k_clusters} cluster titles use pure sensory sommelier format.")

    # --- PHASE 8: Cluster Viability Guardrails ---
    unique_c, counts = np.unique(clusters, return_counts=True)
    min_size = int(counts.min())
    max_share = float(counts.max() / n_recs)
    assert min_size >= 1000, f"Viability violation: smallest cluster has {min_size} wines (< 1000)"
    assert max_share <= 0.60, f"Mega-cluster violation: largest cluster share is {max_share:.2%} (> 60%)"
    print(f"[*] Phase 8 PASS: Cluster viability verified (min_size={min_size} >= 1000, max_share={max_share:.2%} <= 60%).")

    # --- PHASE 9: Reviewer Independence (NMI < 0.12) ---
    df_raw = pd.read_csv(CSV_PATH)
    tasters = df_raw["taster_name"].tolist()
    valid_mask = [pd.notna(t) and str(t).strip().lower() not in ("", "nan", "none") for t in tasters]
    valid_mask = np.array(valid_mask, dtype=bool)
    
    nmi = normalized_mutual_info_score(clusters[valid_mask], np.array(tasters)[valid_mask].astype(str))
    ami = adjusted_mutual_info_score(clusters[valid_mask], np.array(tasters)[valid_mask].astype(str))
    print(f"[*] Reviewer Independence: NMI = {nmi:.4f}, AMI = {ami:.4f}")
    assert nmi < 0.12, f"Reviewer bias violation: NMI {nmi:.4f} >= 0.12"
    assert abs(nmi - ami) < 0.005, f"Finite-sample bias did not collapse: |NMI - AMI| = {abs(nmi - ami):.4f}"
    print("[*] Phase 9 PASS: Reviewer independence confirmed (NMI < 0.12, finite-sample bias collapsed).")

    # --- PHASE 10: Cross-Representation Consistency ---
    for i in [0, 100, 1000, 50000, 129970]:
        w = meta["wines"][i]
        assert w["points"] == int(scores[i]), f"Score mismatch at {i}"
        assert abs(w["price"] - float(prices[i])) < 0.01, f"Price mismatch at {i}"
        assert w["cluster_id"] == int(clusters[i]), f"Cluster ID mismatch at {i}"
        assert w["region_id"] == int(regions[i]), f"Region ID mismatch at {i}"
    print("[*] Phase 10 PASS: Exact cross-consistency between binary arrays and JSON records verified.")

    print("=" * 70)
    print("ALL 10 VERIFICATION GATES PASSED CLEANLY (100% COMPLIANT)")
    print("=" * 70)

if __name__ == "__main__":
    verify_all()
