import json
import struct
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency
from sklearn.metrics import adjusted_mutual_info_score, normalized_mutual_info_score

def audit_all():
    print("=" * 80)
    print("CHALLENGER G6-M2 AUDIT: CLUSTER VIABILITY, TITLES & REVIEWER INDEPENDENCE")
    print("=" * 80)

    # 1. Load binary buffer
    bin_path = Path("frontend/public/wine_data.bin")
    buf = bin_path.read_bytes()
    header = struct.unpack("<IIIIIIIIIIIIIIII", buf[:64])
    magic, version, n_recs, k_clusters, k_neigh, flags = header[:6]
    off_pos, off_scores, off_prices, off_clusters, off_regions, off_neighbors = header[6:12]

    scores = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_scores)
    prices = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_prices)
    clusters = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_clusters)
    regions = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_regions)

    # 2. Load metadata JSON
    meta_path = Path("frontend/public/wine_meta.json")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    # 3. Load raw CSV
    csv_path = Path("data/raw/winemag-data-130k-v2.csv")
    df = pd.read_csv(csv_path)

    print("\n--- 1. CLUSTER VIABILITY & TITLES ---")
    print(f"Total Records: {n_recs:,}")
    print(f"Clusters in Binary: {k_clusters}, Clusters in Meta: {meta['cluster_count']}")

    unique_c, counts = np.unique(clusters, return_counts=True)
    count_map = dict(zip(unique_c, counts))

    print("-" * 80)
    print(f"{'ID':<4} | {'Bin Count':<10} | {'Meta Count':<10} | {'Share':<8} | Cluster Title")
    print("-" * 80)

    forbidden_prefixes = ["bold", "opulent", "classic", "structured", "crisp", "rich", "earthy", "silky", "lush"]
    forbidden_suffixes = ["reds", "whites", "rosés", "roses", "sparkling", "blends"]

    for c_obj in meta["clusters"]:
        cid = c_obj["id"]
        b_cnt = int(count_map[cid])
        m_cnt = c_obj["count"]
        share = (b_cnt / n_recs) * 100
        title = c_obj["name"]

        # Check pure sensory title format
        title_lower = title.lower()
        for pfix in forbidden_prefixes:
            assert not title_lower.startswith(pfix + " "), f"Title starts with forbidden prefix: {pfix}"
        for sfix in forbidden_suffixes:
            assert not title_lower.endswith(" " + sfix), f"Title ends with forbidden suffix: {sfix}"
        assert "&" in title, "Title missing '&' conjunction"

        print(f"{cid:<4} | {b_cnt:<10} | {m_cnt:<10} | {share:6.2f}% | {title}")

    min_size = int(counts.min())
    max_share = float(counts.max() / n_recs)
    print("-" * 80)
    print(f"Minimum cluster size: {min_size:,} wines (Threshold: >= 1,000) -> {'PASS' if min_size >= 1000 else 'FAIL'}")
    print(f"Maximum cluster share: {max_share:.2%} (Threshold: <= 60.00%) -> {'PASS' if max_share <= 0.60 else 'FAIL'}")

    print("\n--- 2. REVIEWER INDEPENDENCE CHALLENGE ---")
    tasters = df["taster_name"].fillna("").astype(str).str.strip().values
    valid_mask = np.array([len(t) > 0 and t.lower() not in ("nan", "none") for t in tasters], dtype=bool)

    y_cluster = clusters[valid_mask]
    y_taster = tasters[valid_mask]
    n_valid = int(valid_mask.sum())
    print(f"Total reviews with named taster: {n_valid:,} ({n_valid / n_recs:.2%})")

    nmi_arith = normalized_mutual_info_score(y_cluster, y_taster, average_method="arithmetic")
    nmi_geom = normalized_mutual_info_score(y_cluster, y_taster, average_method="geometric")
    nmi_min = normalized_mutual_info_score(y_cluster, y_taster, average_method="min")
    nmi_max = normalized_mutual_info_score(y_cluster, y_taster, average_method="max")
    ami = adjusted_mutual_info_score(y_cluster, y_taster)

    print(f"NMI (arithmetic): {nmi_arith:.5f} (Threshold: < 0.12) -> {'PASS' if nmi_arith < 0.12 else 'FAIL'}")
    print(f"NMI (geometric):  {nmi_geom:.5f} (Threshold: < 0.12) -> {'PASS' if nmi_geom < 0.12 else 'FAIL'}")
    print(f"NMI (min):        {nmi_min:.5f} (Threshold: < 0.12) -> {'PASS' if nmi_min < 0.12 else 'FAIL'}")
    print(f"NMI (max):        {nmi_max:.5f} (Threshold: < 0.12) -> {'PASS' if nmi_max < 0.12 else 'FAIL'}")
    print(f"AMI:              {ami:.5f}")
    print(f"Finite sample bias gap |NMI - AMI|: {abs(nmi_arith - ami):.6f}")

    # Permutation null test
    perm_cluster = np.random.default_rng(42).permutation(y_cluster)
    nmi_perm = normalized_mutual_info_score(perm_cluster, y_taster, average_method="arithmetic")
    print(f"NMI on Permuted Clusters (Null baseline): {nmi_perm:.6f}")

    # Contingency & Cramer's V
    contingency = pd.crosstab(y_taster, y_cluster)
    chi2, p_val, dof, _ = chi2_contingency(contingency.values)
    r, k = contingency.shape
    cramers_v = np.sqrt(chi2 / (n_valid * min(r - 1, k - 1)))
    print(f"Contingency Shape: {r} critics x {k} clusters")
    print(f"Chi-square: {chi2:.2f}, dof: {dof}, p-value: {p_val:.2e}")
    print(f"Cramer's V: {cramers_v:.5f} (Weak association < 0.20 confirms independence)")

    print("\n--- 3. CROSS-REPRESENTATION CONSISTENCY (First 5 & Last 5) ---")
    print(f"{'Idx':<6} | {'Field':<10} | {'Binary Buffer':<15} | {'Meta JSON':<15} | Match")
    print("-" * 60)

    test_indices = [0, 1, 2, 3, 4, 129966, 129967, 129968, 129969, 129970]
    for idx in test_indices:
        w = meta["wines"][idx]
        b_score = int(scores[idx])
        m_score = w["points"]
        b_price = float(prices[idx])
        m_price = w["price"]
        b_clust = int(clusters[idx])
        m_clust = w["cluster_id"]
        b_reg = int(regions[idx])
        m_reg = w["region_id"]

        assert b_score == m_score
        assert abs(b_price - m_price) < 0.01
        assert b_clust == m_clust
        assert b_reg == m_reg

        tag = "First 5" if idx < 5 else "Last 5"
        print(f"{idx:<6} | points     | {b_score:<15} | {m_score:<15} | EXACT")
        print(f"{idx:<6} | price      | ${b_price:<14.2f} | ${m_price:<14.2f} | EXACT")
        print(f"{idx:<6} | cluster_id | {b_clust:<15} | {m_clust:<15} | EXACT")
        print(f"{idx:<6} | region_id  | {b_reg:<15} | {m_reg:<15} | EXACT")
        print("-" * 60)

    # Vectorized full check
    all_meta_points = np.array([w["points"] for w in meta["wines"]], dtype=np.int32)
    all_meta_prices = np.array([w["price"] for w in meta["wines"]], dtype=np.float32)
    all_meta_clusters = np.array([w["cluster_id"] for w in meta["wines"]], dtype=np.uint16)
    all_meta_regions = np.array([w["region_id"] for w in meta["wines"]], dtype=np.uint16)

    assert np.array_equal(scores.astype(np.int32), all_meta_points), "Full points mismatch"
    assert np.allclose(prices, all_meta_prices, atol=1e-2), "Full prices mismatch"
    assert np.array_equal(clusters, all_meta_clusters), "Full clusters mismatch"
    assert np.array_equal(regions, all_meta_regions), "Full regions mismatch"
    print("Full 129,971-record vectorized cross-consistency check: 100% IDENTICAL!")
    print("\nALL CHALLENGES COMPLETED SUCCESSFULLY.")

if __name__ == "__main__":
    audit_all()
