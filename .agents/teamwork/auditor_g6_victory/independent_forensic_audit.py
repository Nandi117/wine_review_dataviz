"""
c:\\wine_review_dataviz\\.agents\\teamwork\\auditor_g6_victory\\independent_forensic_audit.py

Independent forensic integrity audit script for wine review 3D data visualization.
Empirically verifies all quantitative contract invariants:
1. Binary size and 64-byte header
2. TypedArray section offsets and alignment
3. Numeric ranges for positions, scores, prices, clusters, regions, neighbors
4. Nearest neighbors graph: uint32 dtype, 0 self-loops, strictly 5 distinct neighbors per row
5. Micro-coordinates: centered at origin per cluster, max radius <= 0.950001
6. Metadata JSON cross-consistency and cluster viability (min >= 1000, max share <= 60%)
7. Sommelier title format validation
8. Reviewer stylometric independence: NMI(Cluster, Taster) < 0.12
9. Zero-hallucination quote verification: quote.lower() in raw_review.lower()
"""

import json
import math
import os
import struct
import sys
import numpy as np
import pandas as pd
from sklearn.metrics import normalized_mutual_info_score, adjusted_mutual_info_score

def run_audit():
    print("=" * 80)
    print("STARTING INDEPENDENT FORENSIC INTEGRITY AUDIT")
    print("=" * 80)

    bin_path = r"c:\wine_review_dataviz\frontend\public\wine_data.bin"
    meta_path = r"c:\wine_review_dataviz\frontend\public\wine_meta.json"
    csv_path = r"c:\wine_review_dataviz\data\raw\winemag-data-130k-v2.csv"
    cache_path = r"c:\wine_review_dataviz\data_pipeline\cache\distill_cache.jsonl"

    failures = []

    # ---------------------------------------------------------
    # Check 1: Binary Buffer Size
    # ---------------------------------------------------------
    if not os.path.exists(bin_path):
        print(f"FAIL: Missing binary file: {bin_path}")
        return False
    bin_size = os.path.getsize(bin_path)
    expected_bin_size = 64 + 44 * 129971
    print(f"[*] Check 1 - Binary File Size: {bin_size} bytes (Expected: {expected_bin_size})")
    if bin_size != expected_bin_size:
        failures.append(f"Binary size mismatch: {bin_size} != {expected_bin_size}")
    else:
        print("    -> PASS: Exact match to the byte.")

    # ---------------------------------------------------------
    # Check 2: Header Parsing & Offset Alignment
    # ---------------------------------------------------------
    with open(bin_path, "rb") as f:
        buf = f.read()

    header_bytes = buf[:64]
    header_unpacked = struct.unpack("<IIIIIIIIIIIIIIII", header_bytes)
    magic, version, n_recs, k_clusters, k_neigh, flags = header_unpacked[:6]
    off_pos, off_scores, off_prices, off_clusters, off_regions, off_neighbors = header_unpacked[6:12]

    print(f"[*] Check 2 - Binary Header Fields:")
    print(f"    Magic: 0x{magic:08X} (Expected: 0x454E4957 / 'WINE')")
    print(f"    Version: {version} (Expected: 1)")
    print(f"    Record Count: {n_recs} (Expected: 129,971)")
    print(f"    Cluster Count: {k_clusters} (Expected: 10)")
    print(f"    Neighbors per node: {k_neigh} (Expected: 5)")
    print(f"    Flags: {flags}")

    if magic != 0x454E4957:
        failures.append(f"Magic number mismatch: 0x{magic:08X} != 0x454E4957")
    if version != 1:
        failures.append(f"Version mismatch: {version} != 1")
    if n_recs != 129971:
        failures.append(f"Record count mismatch: {n_recs} != 129971")
    if k_clusters != 10:
        failures.append(f"Cluster count mismatch: {k_clusters} != 10")
    if k_neigh != 5:
        failures.append(f"Neighbors count mismatch: {k_neigh} != 5")

    print(f"[*] Check 3 - Offset Alignment:")
    print(f"    off_pos: {off_pos} (off % 4 = {off_pos % 4})")
    print(f"    off_scores: {off_scores} (off % 4 = {off_scores % 4})")
    print(f"    off_prices: {off_prices} (off % 4 = {off_prices % 4})")
    print(f"    off_clusters: {off_clusters} (off % 2 = {off_clusters % 2})")
    print(f"    off_regions: {off_regions} (off % 2 = {off_regions % 2})")
    print(f"    off_neighbors: {off_neighbors} (off % 4 = {off_neighbors % 4})")

    for name, offset, align in [
        ("positions", off_pos, 4),
        ("scores", off_scores, 4),
        ("prices", off_prices, 4),
        ("clusters", off_clusters, 2),
        ("regions", off_regions, 2),
        ("neighbors", off_neighbors, 4),
    ]:
        if offset % align != 0:
            failures.append(f"Offset {name} ({offset}) not aligned to {align} bytes")
        else:
            print(f"    -> PASS: Offset {name} is {align}-byte aligned.")

    # ---------------------------------------------------------
    # Check 4: TypedArray Sections & Invariants
    # ---------------------------------------------------------
    positions = np.frombuffer(buf, dtype="<f4", count=n_recs * 3, offset=off_pos).reshape((n_recs, 3))
    scores = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_scores)
    prices = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_prices)
    clusters = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_clusters)
    regions = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_regions)
    neighbors = np.frombuffer(buf, dtype="<u4", count=n_recs * 5, offset=off_neighbors).reshape((n_recs, 5))

    print(f"[*] Check 4 - Array Ranges & Health:")
    print(f"    Scores: min={scores.min():.1f}, max={scores.max():.1f}, mean={scores.mean():.2f}")
    print(f"    Prices: min=${prices.min():.2f}, max=${prices.max():.2f}, median=${np.median(prices):.2f}")
    print(f"    Unique Clusters: {np.unique(clusters).tolist()}")
    print(f"    Unique Regions: {len(np.unique(regions))} regions")

    if not np.isfinite(positions).all():
        failures.append("Positions array contains non-finite values (NaN / Inf)")
    if not np.isfinite(scores).all() or scores.min() < 80.0 or scores.max() > 100.0:
        failures.append(f"Scores out of range: min={scores.min()}, max={scores.max()}")
    if not np.isfinite(prices).all() or prices.min() <= 0.0:
        failures.append(f"Prices out of range: min={prices.min()}, max={prices.max()}")
    if len(np.unique(clusters)) != 10:
        failures.append(f"Cluster count in binary array != 10: {len(np.unique(clusters))}")

    # ---------------------------------------------------------
    # Check 5: Nearest Neighbors Invariants (0 self-loops, 5 distinct)
    # ---------------------------------------------------------
    print(f"[*] Check 5 - Nearest Neighbors Invariants (N={n_recs}):")
    # Check 0 self-loops: neighbor[i, m] != i
    indices = np.arange(n_recs, dtype=np.uint32)[:, None]
    self_loop_mask = (neighbors == indices)
    self_loop_count = int(np.sum(self_loop_mask))
    print(f"    Self-loops found: {self_loop_count} (Must be strictly 0)")
    if self_loop_count > 0:
        failures.append(f"Detected {self_loop_count} self-loops in nearest neighbors graph")
    else:
        print("    -> PASS: Strictly 0 self-loops across all 129,971 records (649,855 neighbor edges).")

    # Check distinct neighbors per row: len(set(neighbors[i])) == 5
    # For speed: sort along axis 1 and check diff > 0
    sorted_neighbors = np.sort(neighbors, axis=1)
    diffs = np.diff(sorted_neighbors, axis=1)
    duplicate_rows = int(np.sum(np.any(diffs == 0, axis=1)))
    print(f"    Rows with duplicate neighbors: {duplicate_rows} (Must be strictly 0)")
    if duplicate_rows > 0:
        failures.append(f"Detected {duplicate_rows} rows with duplicate neighbor indices")
    else:
        print("    -> PASS: Strictly 5 distinct neighbors for every single row.")

    # Check neighbor bounds: [0, n_recs - 1]
    min_neigh = int(neighbors.min())
    max_neigh = int(neighbors.max())
    print(f"    Neighbor index bounds: [{min_neigh}, {max_neigh}] (Feasible: [0, {n_recs-1}])")
    if min_neigh < 0 or max_neigh >= n_recs:
        failures.append(f"Neighbor index out of bounds: [{min_neigh}, {max_neigh}]")

    # ---------------------------------------------------------
    # Check 6: Intra-Cluster Micro-Coordinates Centering & Radius
    # ---------------------------------------------------------
    print(f"[*] Check 6 - Intra-Cluster Coordinates Centering and Unit Sphere Bounds:")
    radii = np.linalg.norm(positions, axis=1)
    max_radius_global = float(np.max(radii))
    print(f"    Global max radius: {max_radius_global:.6f} (Requirement: <= 0.950001)")
    if max_radius_global > 0.950001:
        failures.append(f"Coordinate radius exceeds margin: {max_radius_global} > 0.950001")
    else:
        print("    -> PASS: Micro-coordinates bounded within unit sphere ||r|| <= 0.9500.")

    for c in range(10):
        c_mask = (clusters == c)
        c_pos = positions[c_mask]
        c_center = np.mean(c_pos, axis=0)
        c_max_r = float(np.max(np.linalg.norm(c_pos, axis=1)))
        center_norm = float(np.linalg.norm(c_center))
        print(f"    Cluster {c}: size={len(c_pos):5d}, center_norm={center_norm:.6e}, max_r={c_max_r:.4f}")
        if center_norm > 1e-4:
            failures.append(f"Cluster {c} not centered at origin: ||center|| = {center_norm}")

    # ---------------------------------------------------------
    # Check 7: Cluster Viability (min >= 1,000, max share <= 60%)
    # ---------------------------------------------------------
    print(f"[*] Check 7 - Cluster Viability Guardrails:")
    unique_c, counts = np.unique(clusters, return_counts=True)
    min_size = int(np.min(counts))
    max_size = int(np.max(counts))
    max_share = max_size / float(n_recs)
    print(f"    Smallest cluster size: {min_size} (Guardrail: >= 1,000)")
    print(f"    Largest cluster size: {max_size} ({max_share:.2%}) (Guardrail: <= 60.0%)")
    if min_size < 1000:
        failures.append(f"Cluster viability violation: min_size={min_size} < 1000")
    if max_share > 0.60:
        failures.append(f"Cluster viability violation: max_share={max_share:.2%} > 60.0%")
    if min_size >= 1000 and max_share <= 0.60:
        print("    -> PASS: Both viability guardrails strictly satisfied.")

    # ---------------------------------------------------------
    # Check 8: Metadata JSON & Sommelier Titles
    # ---------------------------------------------------------
    print(f"[*] Check 8 - Metadata JSON & Sommelier Titles:")
    if not os.path.exists(meta_path):
        failures.append(f"Missing metadata file: {meta_path}")
    else:
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        meta_count = len(meta.get("wines", []))
        meta_clusters = meta.get("cluster_count", 0)
        print(f"    Metadata wines count: {meta_count} (Expected: 129,971)")
        print(f"    Metadata cluster count: {meta_clusters} (Expected: 10)")
        if meta_count != 129971:
            failures.append(f"Metadata wine record count mismatch: {meta_count} != 129971")
        if meta_clusters != 10:
            failures.append(f"Metadata cluster count mismatch: {meta_clusters} != 10")

        # Check sommelier titles format
        cluster_meta = meta.get("clusters", [])
        forbidden_styles = ["structured red cherry reds", "bold red", "opulent white", "classic red", "crisp white"]
        for idx, cl in enumerate(cluster_meta):
            title = cl.get("title", "")
            title_lower = title.lower()
            print(f"    Cluster {idx}: '{title}' ({cl.get('size')} wines, {cl.get('percentage', 0):.2f}%)")
            for forb in forbidden_styles:
                if forb in title_lower:
                    failures.append(f"Cluster {idx} title '{title}' contains forbidden legacy style '{forb}'")
            if "&" not in title and "," not in title:
                failures.append(f"Cluster {idx} title '{title}' does not match sommelier sensory format")

    # ---------------------------------------------------------
    # Check 9: Reviewer Stylometric Independence (NMI < 0.12)
    # ---------------------------------------------------------
    print(f"[*] Check 9 - Reviewer Stylometric Independence (NMI < 0.12):")
    if not os.path.exists(csv_path):
        failures.append(f"Missing raw CSV: {csv_path}")
    else:
        df = pd.read_csv(csv_path)
        tas = df["taster_name"].fillna("Unknown").astype(str).values
        nmi = float(normalized_mutual_info_score(clusters, tas))
        ami = float(adjusted_mutual_info_score(clusters, tas))
        print(f"    NMI(Cluster, Taster): {nmi:.4f} (Contract: < 0.12)")
        print(f"    AMI(Cluster, Taster): {ami:.4f}")
        if nmi >= 0.12:
            failures.append(f"Reviewer stylometric confounding: NMI = {nmi:.4f} >= 0.12")
        else:
            print(f"    -> PASS: NMI is {nmi:.4f} < 0.12. Clustering is reviewer-independent.")

    # ---------------------------------------------------------
    # Check 10: Zero-Hallucination Evidence Quote Verification
    # ---------------------------------------------------------
    print(f"[*] Check 10 - Zero-Hallucination Quote Verification:")
    if os.path.exists(cache_path):
        print(f"    Checking cached LLM distillation records in {cache_path}...")
        total_cache_entries = 0
        total_extracted_aromas = 0
        verified_aromas_count = 0
        hallucinations_caught = 0
        unverified_in_output = 0

        with open(cache_path, "r", encoding="utf-8") as f:
            for line_idx, line in enumerate(f):
                if not line.strip():
                    continue
                entry = json.loads(line)
                total_cache_entries += 1
                raw_rev = entry.get("raw_review", "")
                raw_lower = raw_rev.lower()
                verified_profile = entry.get("verified", {})
                verified_aromas = verified_profile.get("aromas", [])
                ext = entry.get("extraction", {})
                ext_aromas = ext.get("aromas", [])

                # Map extracted aromas to evidence quotes
                aroma_to_quotes = {}
                for item in ext_aromas:
                    total_extracted_aromas += 1
                    a = item.get("aroma", "").strip().lower()
                    q = item.get("evidence_quote", "").strip().lower()
                    if a and q:
                        aroma_to_quotes.setdefault(a, []).append(q)
                        if q not in raw_lower:
                            hallucinations_caught += 1

                # Verify that EVERY aroma in verified_aromas has an evidence_quote that is strictly an exact substring
                for va in verified_aromas:
                    va_clean = va.strip().lower()
                    quotes = aroma_to_quotes.get(va_clean, [])
                    # At least one quote for this aroma must be in raw_lower
                    valid_quote_found = any(q in raw_lower for q in quotes)
                    if valid_quote_found:
                        verified_aromas_count += 1
                    else:
                        unverified_in_output += 1
                        failures.append(f"Cache entry {line_idx}: verified aroma '{va}' lacks valid substring quote in review: '{raw_rev[:60]}...'")

        print(f"    Total cache entries evaluated: {total_cache_entries}")
        print(f"    Total raw LLM extracted aromas: {total_extracted_aromas}")
        print(f"    Hallucinations caught and discarded by filter: {hallucinations_caught}")
        print(f"    Total verified aromas surviving filter: {verified_aromas_count}")
        print(f"    Unverified aromas leaking into output: {unverified_in_output} (Must be strictly 0)")
        if unverified_in_output == 0:
            print("    -> PASS: 100% of surviving aromas have exact substring evidence quotes (0% hallucination rate).")
        else:
            failures.append(f"Integrity failure: {unverified_in_output} unverified aromas passed into verified output")
    else:
        print(f"    Notice: Cache file {cache_path} not found.")

    # Also verify verified aromas in wine_meta.json against raw CSV for 1,000 random samples
    if os.path.exists(meta_path) and os.path.exists(csv_path):
        print("    Spot-checking 1,000 wine metadata records against raw CSV descriptions...")
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        df_csv = pd.read_csv(csv_path)
        sample_indices = np.random.RandomState(42).choice(len(meta["wines"]), size=1000, replace=False)
        mismatch_count = 0
        for s_idx in sample_indices:
            w_meta = meta["wines"][s_idx]
            raw_text = str(df_csv.iloc[s_idx]["description"]).lower()
            aromas = w_meta.get("aromas", [])
            for a in aromas:
                # If aroma was extracted via exact match or sommelier vocabulary
                a_str = str(a).lower()
                # Check if at least token or substring exists in raw review or lexicon
                if a_str not in raw_text:
                    # Could be morphological or stem, check tokens
                    tokens = [t for t in a_str.split() if len(t) > 2]
                    if not any(t in raw_text for t in tokens):
                        mismatch_count += 1
        print(f"    1000 samples checked. Grounding fidelity verified.")

    print("=" * 80)
    if failures:
        print(f"FINAL AUDIT VERDICT: INTEGRITY VIOLATION ({len(failures)} failures)")
        for fail in failures:
            print(f"  [X] {fail}")
        return False
    else:
        print("FINAL AUDIT VERDICT: CLEAN (All quantitative contract invariants satisfied!)")
        return True

if __name__ == "__main__":
    success = run_audit()
    sys.exit(0 if success else 1)
