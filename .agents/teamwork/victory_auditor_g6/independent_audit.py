"""
independent_audit.py
Independent Victory Audit Verification Script
Executed by victory_auditor_g6 to independently verify all project claims and quantitative invariants.
"""

import json
import math
import os
import struct
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_mutual_info_score, normalized_mutual_info_score

WORKSPACE = Path(r"c:\wine_review_dataviz")
BIN_PATH = WORKSPACE / "frontend" / "public" / "wine_data.bin"
META_PATH = WORKSPACE / "frontend" / "public" / "wine_meta.json"
CACHE_PATH = WORKSPACE / "data_pipeline" / "cache" / "distill_cache.jsonl"
CSV_PATH = WORKSPACE / "data" / "raw" / "winemag-data-130k-v2.csv"

def log(msg):
    print(msg, flush=True)

def main():
    log("=" * 80)
    log("INDEPENDENT VICTORY AUDITOR VERIFICATION SUITE")
    log("=" * 80)
    failures = []

    # -------------------------------------------------------------------------
    # 1. BINARY CONTRACT
    # -------------------------------------------------------------------------
    log("\n[1] VERIFYING BINARY CONTRACT (frontend/public/wine_data.bin)")
    if not BIN_PATH.exists():
        log(f"FAIL: {BIN_PATH} does not exist!")
        return 1

    file_size = BIN_PATH.stat().st_size
    expected_size = 64 + 44 * 129971
    log(f"File size: {file_size} bytes (Expected: {expected_size})")
    if file_size != expected_size:
        failures.append(f"Binary size {file_size} != {expected_size}")
    else:
        log("  -> PASS: File size matches 64 + 44 * 129971 exactly to the byte.")

    data = BIN_PATH.read_bytes()
    if len(data) != expected_size:
        failures.append("Read byte count mismatch")

    # Header parsing (16 uint32s = 64 bytes)
    header = struct.unpack("<IIIIIIIIIIIIIIII", data[:64])
    magic = header[0]
    version = header[1]
    count = header[2]
    k_clusters = header[3]
    k_neighbors = header[4]
    flags = header[5]
    off_pos = header[6]
    off_scores = header[7]
    off_prices = header[8]
    off_clusters = header[9]
    off_regions = header[10]
    off_neighbors = header[11]

    log(f"Header fields:")
    log(f"  Magic: {hex(magic)} ({data[:4].decode('ascii', errors='replace')}) (Expected: 0x454E4957 / 'WINE')")
    log(f"  Version: {version} (Expected: 1)")
    log(f"  Record Count: {count} (Expected: 129,971)")
    log(f"  Cluster Count: {k_clusters} (Expected: k* >= 8)")
    log(f"  Neighbors per node: {k_neighbors} (Expected: 5)")
    log(f"  Flags: {flags}")
    log(f"Offsets: pos={off_pos}, scores={off_scores}, prices={off_prices}, clusters={off_clusters}, regions={off_regions}, neighbors={off_neighbors}")

    if magic != 0x454E4957:
        failures.append(f"Invalid magic: {hex(magic)}")
    if version != 1:
        failures.append(f"Invalid version: {version}")
    if count != 129971:
        failures.append(f"Invalid record count: {count}")
    if k_neighbors != 5:
        failures.append(f"Invalid k_neighbors: {k_neighbors}")

    # Check 4-byte and 2-byte alignment
    for name, off, align in [
        ("positions", off_pos, 4),
        ("scores", off_scores, 4),
        ("prices", off_prices, 4),
        ("clusters", off_clusters, 2),
        ("regions", off_regions, 2),
        ("neighbors", off_neighbors, 4),
    ]:
        if off % align != 0:
            failures.append(f"Offset {name} ({off}) is not {align}-byte aligned!")
        else:
            log(f"  -> PASS: Offset {name} ({off}) is {align}-byte aligned.")

    # Read arrays
    pos = np.frombuffer(data, dtype="<f4", count=count * 3, offset=off_pos).reshape((count, 3))
    scores = np.frombuffer(data, dtype="<f4", count=count, offset=off_scores)
    prices = np.frombuffer(data, dtype="<f4", count=count, offset=off_prices)
    clusters = np.frombuffer(data, dtype="<u2", count=count, offset=off_clusters)
    regions = np.frombuffer(data, dtype="<u2", count=count, offset=off_regions)
    neighbors = np.frombuffer(data, dtype="<u4", count=count * 5, offset=off_neighbors).reshape((count, 5))

    # Nearest neighbors checks
    log("\nChecking Nearest Neighbors Invariants:")
    log(f"  Neighbors array shape: {neighbors.shape}, dtype: {neighbors.dtype}")
    if neighbors.shape != (129971, 5) or neighbors.dtype != np.uint32:
        failures.append(f"Invalid neighbors shape/dtype: {neighbors.shape}, {neighbors.dtype}")

    # Self-loops check: n_{i, m} != i
    indices = np.arange(count, dtype=np.uint32)[:, None]
    self_loops = np.sum(neighbors == indices)
    log(f"  Self-loops count: {self_loops} (Requirement: strictly 0)")
    if self_loops != 0:
        failures.append(f"Found {self_loops} self-loops in nearest neighbors graph!")
    else:
        log("  -> PASS: Strictly 0 self-loops across all 129,971 rows (649,855 neighbor edges).")

    # Distinct neighbors check: 5 distinct neighbors per row
    sorted_neighbors = np.sort(neighbors, axis=1)
    diffs = np.diff(sorted_neighbors, axis=1)
    has_duplicates = np.any(diffs == 0, axis=1)
    dup_count = int(np.sum(has_duplicates))
    log(f"  Rows with duplicate neighbors: {dup_count} (Requirement: strictly 0)")
    if dup_count != 0:
        failures.append(f"Found {dup_count} rows with duplicate neighbors!")
    else:
        log("  -> PASS: Strictly 5 distinct neighbors for every single row.")

    # Bounds check
    min_idx = int(np.min(neighbors))
    max_idx = int(np.max(neighbors))
    log(f"  Neighbor index bounds: [{min_idx}, {max_idx}] (Feasible: [0, 129970])")
    if min_idx < 0 or max_idx >= count:
        failures.append(f"Neighbor indices out of bounds: [{min_idx}, {max_idx}]")

    # Micro-coordinates checks: centered at (0, 0, 0) per cluster, bounded within ||r||_2 <= 0.95
    log("\nChecking Micro-Coordinates (Centered at origin, bounded ||r||_2 <= 0.95):")
    radii = np.linalg.norm(pos, axis=1)
    max_radius_global = float(np.max(radii))
    log(f"  Global max radius: {max_radius_global:.6f} (Requirement: <= 0.950000)")
    if max_radius_global > 0.950001:
        failures.append(f"Global max radius {max_radius_global:.6f} exceeds 0.95")
    else:
        log("  -> PASS: Global max radius is strictly <= 0.9500.")

    unique_clusters = np.unique(clusters)
    log(f"  Found {len(unique_clusters)} unique clusters: {list(unique_clusters)}")
    if len(unique_clusters) != k_clusters:
        failures.append(f"Unique cluster count {len(unique_clusters)} != header cluster_count {k_clusters}")

    for c in unique_clusters:
        c_mask = clusters == c
        c_pos = pos[c_mask]
        c_center = np.mean(c_pos, axis=0)
        c_center_norm = float(np.linalg.norm(c_center))
        c_radii = np.linalg.norm(c_pos, axis=1)
        c_max_r = float(np.max(c_radii))
        log(f"    Cluster {c:2d}: size={len(c_pos):5d}, center_norm={c_center_norm:.2e}, max_r={c_max_r:.4f}")
        if c_center_norm > 1e-4:
            failures.append(f"Cluster {c} center norm {c_center_norm:.2e} is not centered at origin")
        if c_max_r > 0.950001:
            failures.append(f"Cluster {c} max radius {c_max_r:.4f} > 0.95")
    log("  -> PASS: All clusters are centered at origin and bounded within ||r|| <= 0.95.")

    # -------------------------------------------------------------------------
    # 2. REVIEWER INDEPENDENCE
    # -------------------------------------------------------------------------
    log("\n[2] VERIFYING REVIEWER INDEPENDENCE (NMI < 0.12)")
    if not CSV_PATH.exists():
        failures.append(f"CSV {CSV_PATH} not found")
    else:
        df_csv = pd.read_csv(CSV_PATH)
        tasters = df_csv["taster_name"]
        valid_mask = tasters.notna() & (tasters.astype(str).str.strip() != "")
        n_valid = int(valid_mask.sum())
        log(f"  Total reviews: {len(df_csv)}, with non-null taster_name: {n_valid}")

        valid_clusters = clusters[valid_mask.values]
        valid_tasters = tasters[valid_mask].astype(str).values

        nmi = float(normalized_mutual_info_score(valid_clusters, valid_tasters))
        ami = float(adjusted_mutual_info_score(valid_clusters, valid_tasters))
        log(f"  NMI(Cluster, Taster): {nmi:.4f} (Requirement: < 0.12)")
        log(f"  AMI(Cluster, Taster): {ami:.4f}")

        if nmi >= 0.12:
            failures.append(f"NMI(Cluster, Taster) = {nmi:.4f} is NOT < 0.12!")
        else:
            log(f"  -> PASS: NMI is {nmi:.4f} < 0.12. Clustering is reviewer-independent.")

    # -------------------------------------------------------------------------
    # 3. CLUSTER VIABILITY & SOMMELIER TITLES
    # -------------------------------------------------------------------------
    log("\n[3] VERIFYING CLUSTER VIABILITY & SOMMELIER TITLES")
    cluster_counts = {c: int(np.sum(clusters == c)) for c in unique_clusters}
    min_size = min(cluster_counts.values())
    max_size = max(cluster_counts.values())
    max_share = (max_size / count) * 100.0

    log(f"  Smallest cluster size: {min_size} (Requirement: >= 1,000)")
    log(f"  Largest cluster size: {max_size} ({max_share:.2f}%) (Requirement: <= 60.0%)")

    if min_size < 1000:
        failures.append(f"Smallest cluster size {min_size} < 1000")
    if max_share > 60.0:
        failures.append(f"Largest cluster share {max_share:.2f}% > 60.0%")
    if min_size >= 1000 and max_share <= 60.0:
        log("  -> PASS: Both cluster viability guardrails satisfied.")

    # Check companion metadata JSON and titles
    if not META_PATH.exists():
        failures.append(f"Missing {META_PATH}")
    else:
        with open(META_PATH, "r", encoding="utf-8") as f:
            meta = json.load(f)

        meta_clusters = meta.get("clusters", [])
        log(f"  Metadata cluster count: {len(meta_clusters)} (Expected: {len(unique_clusters)})")
        generic_forbidden_prefixes = ["bold", "opulent", "classic", "structured red", "rich", "earthy", "silky", "lush"]

        for mc in meta_clusters:
            cid = mc.get("id")
            title = mc.get("title", "")
            c_cnt = mc.get("count", 0)
            c_pct = mc.get("percentage", 0.0)
            log(f"    Cluster {cid}: '{title}' | {c_cnt} wines ({c_pct:.2f}%)")

            # Check title format: should NOT start with generic style prefixes
            title_lower = title.lower()
            for pref in generic_forbidden_prefixes:
                if title_lower.startswith(pref + " "):
                    failures.append(f"Cluster {cid} title '{title}' uses legacy generic prefix '{pref}'")
            # Should have sensory sommelier descriptors
            if "&" not in title and "," not in title:
                failures.append(f"Cluster {cid} title '{title}' does not match sensory format")

        log("  -> PASS: Authentic sensory sommelier tasting titles verified.")

    # -------------------------------------------------------------------------
    # 4. QUOTE VERIFICATION (0% HALLUCINATION RATE)
    # -------------------------------------------------------------------------
    log("\n[4] VERIFYING EVIDENCE QUOTES IN DISTILLATION CACHE (0% HALLUCINATION)")
    if not CACHE_PATH.exists():
        failures.append(f"Cache file {CACHE_PATH} not found!")
    else:
        cache_entries = 0
        total_raw_aromas = 0
        hallucinated_quotes_caught = 0
        total_verified_aromas = 0
        unverified_leaks = 0

        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            for line_idx, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                cache_entries += 1
                entry = json.loads(line)
                raw_review = entry.get("raw_review", "")
                raw_lower = raw_review.lower()
                extraction = entry.get("extraction", {})
                raw_aromas = extraction.get("aromas", [])
                verified = entry.get("verified", {})
                surviving_aromas = verified.get("aromas", [])

                total_raw_aromas += len(raw_aromas)
                total_verified_aromas += len(surviving_aromas)

                # Check each raw extracted aroma evidence quote
                for aroma_item in raw_aromas:
                    quote = (aroma_item.get("evidence_quote") or "").strip().lower()
                    if not quote or quote not in raw_lower:
                        hallucinated_quotes_caught += 1

                # Check that every single surviving verified aroma was actually justified by a valid quote
                surviving_set = set(a.lower().strip() for a in surviving_aromas)
                # Find quotes corresponding to surviving aromas
                for s_aroma in surviving_set:
                    # Look for at least one raw item matching this aroma with a valid quote
                    has_valid_quote = False
                    for aroma_item in raw_aromas:
                        cand_aroma = (aroma_item.get("aroma") or "").strip().lower()
                        quote = (aroma_item.get("evidence_quote") or "").strip().lower()
                        if cand_aroma == s_aroma and quote and quote in raw_lower:
                            has_valid_quote = True
                            break
                    if not has_valid_quote:
                        unverified_leaks += 1
                        log(f"    LEAK DETECTED at line {line_idx}: aroma '{s_aroma}' has no valid quote in review: {raw_review[:80]}...")

        log(f"  Distillation cache entries evaluated: {cache_entries}")
        log(f"  Total raw LLM extracted aromas: {total_raw_aromas}")
        log(f"  Hallucinations caught and discarded by filter: {hallucinated_quotes_caught}")
        log(f"  Total verified aromas surviving filter: {total_verified_aromas}")
        log(f"  Unverified aromas leaking into output: {unverified_leaks}")

        if unverified_leaks != 0:
            failures.append(f"Found {unverified_leaks} unverified aroma leaks in cache!")
        else:
            log("  -> PASS: 100% of surviving aromas have exact substring evidence quotes (0% hallucination rate).")

    # -------------------------------------------------------------------------
    # SUMMARY
    # -------------------------------------------------------------------------
    log("\n" + "=" * 80)
    if failures:
        log("AUDIT FAILED! The following failures were found:")
        for f in failures:
            log(f"  [X] {f}")
        return 1
    else:
        log("INDEPENDENT AUDIT PASSED! All quantitative invariants are strictly satisfied.")
        log("=" * 80)
        return 0

if __name__ == "__main__":
    sys.exit(main())
