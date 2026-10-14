"""
tests/test_challenger_g6_m2_empirical.py

Adversarial empirical verification and stress-testing suite for Milestone G6-M2
(Full Dataset Pipeline Execution - 129,971 records).
Created by challenger_g6_m2_2.

Directly challenges:
1. Cluster viability: min cluster size >= 1000, max cluster share <= 60.0%, 10 clusters.
2. Sensory-only cluster titles: pure sommelier sensory format, strictly zero generic style prefixes/suffixes.
3. Reviewer stylometric independence: NMI < 0.12 across multiple normalization methods, AMI, Cramer's V.
4. Cross-representation consistency: first 5, last 5, and all 129,971 records between wine_data.bin and wine_meta.json.
"""

from __future__ import annotations

import json
import os
import struct
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import pytest
from scipy.stats import chi2_contingency
from sklearn.metrics import adjusted_mutual_info_score, normalized_mutual_info_score


BIN_PATH = Path("frontend/public/wine_data.bin")
META_PATH = Path("frontend/public/wine_meta.json")
CSV_PATH = Path("data/raw/winemag-data-130k-v2.csv")


@pytest.fixture(scope="module")
def binary_data():
    """Reads and parses frontend/public/wine_data.bin directly with struct and numpy."""
    assert BIN_PATH.exists(), f"Missing binary file: {BIN_PATH}"
    buf = BIN_PATH.read_bytes()
    expected_size = 64 + 44 * 129971
    assert len(buf) == expected_size, f"Size error: {len(buf)} != {expected_size}"

    header = struct.unpack("<IIIIIIIIIIIIIIII", buf[:64])
    magic, version, n_recs, k_clusters, k_neigh, flags = header[:6]
    off_pos, off_scores, off_prices, off_clusters, off_regions, off_neighbors = header[6:12]

    scores = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_scores)
    prices = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_prices)
    clusters = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_clusters)
    regions = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_regions)
    positions = np.frombuffer(buf, dtype="<f4", count=n_recs * 3, offset=off_pos).reshape((n_recs, 3))
    neighbors = np.frombuffer(buf, dtype="<u4", count=n_recs * 5, offset=off_neighbors).reshape((n_recs, 5))

    return {
        "raw_buf": buf,
        "magic": magic,
        "version": version,
        "n_recs": n_recs,
        "k_clusters": k_clusters,
        "k_neigh": k_neigh,
        "flags": flags,
        "scores": scores,
        "prices": prices,
        "clusters": clusters,
        "regions": regions,
        "positions": positions,
        "neighbors": neighbors,
    }


@pytest.fixture(scope="module")
def meta_json():
    """Reads and parses frontend/public/wine_meta.json."""
    assert META_PATH.exists(), f"Missing metadata file: {META_PATH}"
    with open(META_PATH, "r", encoding="utf-8") as f:
        meta = json.load(f)
    return meta


@pytest.fixture(scope="module")
def raw_csv():
    """Reads raw CSV dataset."""
    assert CSV_PATH.exists(), f"Missing raw CSV: {CSV_PATH}"
    df = pd.read_csv(CSV_PATH)
    assert len(df) == 129971, f"Expected 129971 rows in raw CSV, got {len(df)}"
    return df


# ==============================================================================
# CHALLENGE 1: Cluster Viability & Pure Sensory Sommelier Titles
# ==============================================================================

class TestClusterViabilityAndSensoryTitles:
    """Empirical challenge on cluster sizes, distribution, and title nomenclature."""

    def test_cluster_count_and_invariants(self, binary_data, meta_json):
        k_bin = binary_data["k_clusters"]
        k_meta = meta_json["cluster_count"]
        assert k_bin == 10, f"Expected k=10, got {k_bin}"
        assert k_meta == 10, f"Expected k=10 in metadata, got {k_meta}"
        assert len(meta_json["clusters"]) == 10

    def test_cluster_viability_guardrails(self, binary_data):
        clusters = binary_data["clusters"]
        n_recs = binary_data["n_recs"]
        unique_c, counts = np.unique(clusters, return_counts=True)

        assert len(unique_c) == 10, f"Expected 10 unique clusters, got {len(unique_c)}"
        assert set(unique_c) == set(range(10)), f"Cluster IDs not dense 0..9: {unique_c}"

        min_size = int(counts.min())
        max_share = float(counts.max() / n_recs)

        # Viability Guardrail 1: min_size >= 1000
        assert min_size >= 1000, f"Cluster viability violated: smallest cluster has {min_size} (< 1000)"

        # Viability Guardrail 2: max_share <= 60.0%
        assert max_share <= 0.60, f"Mega-cluster share violated: largest cluster has {max_share:.2%} (> 60%)"

    def test_binary_cluster_counts_match_meta_json(self, binary_data, meta_json):
        clusters = binary_data["clusters"]
        unique_c, bin_counts = np.unique(clusters, return_counts=True)
        bin_count_map = dict(zip(unique_c, bin_counts))

        for c_obj in meta_json["clusters"]:
            cid = c_obj["id"]
            meta_count = c_obj["count"]
            bin_count = int(bin_count_map[cid])
            assert bin_count == meta_count, (
                f"Cluster {cid} count mismatch: binary has {bin_count}, meta has {meta_count}"
            )
            # Check percentage
            expected_pct = (meta_count / 129971) * 100
            assert abs(c_obj["percentage"] - expected_pct) < 0.05, (
                f"Cluster {cid} percentage mismatch: {c_obj['percentage']} vs expected {expected_pct}"
            )

    def test_pure_sensory_sommelier_titles(self, meta_json):
        """
        Verify all 10 cluster titles follow pure sensory sommelier format
        (e.g., 'Fruit, Acidity & Grippy Tannins & Oak') and contain NO generic style prefixes.
        """
        forbidden_prefixes = [
            "structured red cherry reds",
            "crisp citrus & mineral whites",
            "bold",
            "opulent",
            "classic",
            "structured",
            "crisp",
            "rich",
            "earthy",
            "silky",
            "lush",
        ]
        forbidden_suffixes = [
            "reds",
            "whites",
            "rosés",
            "roses",
            "sparkling",
            "blends",
        ]

        titles = []
        for c_obj in meta_json["clusters"]:
            cid = c_obj["id"]
            name = c_obj["name"]
            titles.append(name)
            name_lower = name.lower()

            # Check forbidden prefixes
            for bad_prefix in forbidden_prefixes:
                assert not name_lower.startswith(bad_prefix + " "), (
                    f"Cluster {cid} title '{name}' illegally starts with forbidden prefix '{bad_prefix}'"
                )
                assert name_lower != bad_prefix, (
                    f"Cluster {cid} title '{name}' is exactly forbidden prefix '{bad_prefix}'"
                )

            # Check forbidden suffixes
            for bad_suffix in forbidden_suffixes:
                assert not name_lower.endswith(" " + bad_suffix), (
                    f"Cluster {cid} title '{name}' illegally ends with forbidden category suffix '{bad_suffix}'"
                )

            # Must contain sensory conjunction '&'
            assert "&" in name, f"Cluster {cid} title '{name}' missing sensory structure connector '&'"

            # Must have at least two sensory parts
            parts = [p.strip() for p in name.split("&")]
            assert len(parts) >= 2, f"Cluster {cid} title '{name}' has fewer than 2 sensory clauses"

        # Check that all 10 titles are distinct
        assert len(set(titles)) == 10, f"Duplicate titles found in clusters: {titles}"


# ==============================================================================
# CHALLENGE 2: Reviewer Stylometric Independence Challenge
# ==============================================================================

class TestReviewerIndependenceChallenge:
    """
    Adversarial verification of reviewer independence.
    Tests NMI across all averaging schemes, AMI, and examines critic distribution contingency.
    """

    def test_reviewer_nmi_under_threshold(self, binary_data, raw_csv):
        clusters = binary_data["clusters"]
        tasters = raw_csv["taster_name"].fillna("").astype(str).str.strip().values

        valid_mask = np.array([len(t) > 0 and t.lower() not in ("nan", "none") for t in tasters], dtype=bool)
        n_valid = int(valid_mask.sum())

        assert n_valid >= 100000, f"Expected >= 100,000 reviewed wines with taster_name, got {n_valid}"

        y_cluster = clusters[valid_mask]
        y_taster = tasters[valid_mask]

        # Calculate NMI with various averaging methods
        nmi_arithmetic = normalized_mutual_info_score(y_cluster, y_taster, average_method="arithmetic")
        nmi_geometric = normalized_mutual_info_score(y_cluster, y_taster, average_method="geometric")
        nmi_min = normalized_mutual_info_score(y_cluster, y_taster, average_method="min")
        nmi_max = normalized_mutual_info_score(y_cluster, y_taster, average_method="max")
        ami = adjusted_mutual_info_score(y_cluster, y_taster)

        print(f"\n[Empirical NMI Results]")
        print(f"  NMI (arithmetic): {nmi_arithmetic:.5f}")
        print(f"  NMI (geometric):  {nmi_geometric:.5f}")
        print(f"  NMI (min):        {nmi_min:.5f}")
        print(f"  NMI (max):        {nmi_max:.5f}")
        print(f"  AMI:              {ami:.5f}")

        # Core requirement: NMI < 0.12
        assert nmi_arithmetic < 0.12, f"NMI (arithmetic) {nmi_arithmetic:.4f} >= 0.12"
        assert nmi_geometric < 0.12, f"NMI (geometric) {nmi_geometric:.4f} >= 0.12"
        assert nmi_max < 0.12, f"NMI (max) {nmi_max:.4f} >= 0.12"

        # Finite-sample bias check: In large sample size (103k), NMI and AMI must converge tightly
        assert abs(nmi_arithmetic - ami) < 0.005, f"Finite-sample gap |NMI - AMI| {abs(nmi_arithmetic - ami):.5f} >= 0.005"

    def test_top_critic_contingency_and_cramers_v(self, binary_data, raw_csv):
        clusters = binary_data["clusters"]
        tasters = raw_csv["taster_name"].fillna("").astype(str).str.strip().values
        valid_mask = np.array([len(t) > 0 and t.lower() not in ("nan", "none") for t in tasters], dtype=bool)

        df_critics = pd.DataFrame({
            "cluster": clusters[valid_mask],
            "taster": tasters[valid_mask]
        })

        contingency = pd.crosstab(df_critics["cluster"], df_critics["taster"])
        cluster_reviewed_totals = contingency.sum(axis=1)

        # 1. Monopolization check: verify NO single critic represents > 50% of any cluster's reviews
        critic_shares = contingency.div(cluster_reviewed_totals, axis=0)
        for c in range(10):
            max_critic_share = float(critic_shares.loc[c].max())
            top_critic = critic_shares.loc[c].idxmax()
            assert max_critic_share < 0.50, (
                f"Cluster {c} is monopolized by critic '{top_critic}' ({max_critic_share:.2%} of cluster reviews)"
            )

        # 2. Breadth check: each of the top 5 critics must have reviews spread across at least 8 of the 10 clusters
        top_5_critics = df_critics["taster"].value_counts().head(5).index.tolist()
        taster_by_cluster = pd.crosstab(df_critics["taster"], df_critics["cluster"])
        for critic in top_5_critics:
            clusters_active = (taster_by_cluster.loc[critic] > 0).sum()
            assert clusters_active >= 8, (
                f"Top critic '{critic}' only appears in {clusters_active} clusters (< 8)"
            )

        # 3. Association strength check: Compute Cramer's V
        chi2, p, dof, _ = chi2_contingency(contingency.values)
        n = contingency.values.sum()
        r, k = contingency.shape
        cramers_v = np.sqrt(chi2 / (n * min(r - 1, k - 1)))

        print(f"\n[Contingency Matrix Analysis]")
        print(f"  Valid critic samples: {n}")
        print(f"  Number of unique critics: {k}")
        print(f"  Number of clusters: {r}")
        print(f"  Chi2: {chi2:.2f}, p-value: {p}")
        print(f"  Cramer's V: {cramers_v:.5f}")

        # Association strength is weak (Cramer's V < 0.20 confirms no reviewer stylometric dominance)
        assert cramers_v < 0.20, f"Cramer's V {cramers_v:.4f} indicates excessive reviewer association"


# ==============================================================================
# CHALLENGE 3: Cross-Representation Consistency Challenge
# ==============================================================================

class TestCrossConsistencyChallenge:
    """Verifies that binary buffer records match JSON metadata records exactly."""

    def test_first_5_records_exact_match(self, binary_data, meta_json):
        scores = binary_data["scores"]
        prices = binary_data["prices"]
        clusters = binary_data["clusters"]
        regions = binary_data["regions"]

        for i in range(5):
            w = meta_json["wines"][i]
            assert int(scores[i]) == w["points"], f"Index {i}: score {scores[i]} != meta points {w['points']}"
            assert abs(float(prices[i]) - w["price"]) < 0.01, f"Index {i}: price {prices[i]} != meta price {w['price']}"
            assert int(clusters[i]) == w["cluster_id"], f"Index {i}: cluster {clusters[i]} != meta cluster_id {w['cluster_id']}"
            assert int(regions[i]) == w["region_id"], f"Index {i}: region {regions[i]} != meta region_id {w['region_id']}"

    def test_last_5_records_exact_match(self, binary_data, meta_json):
        scores = binary_data["scores"]
        prices = binary_data["prices"]
        clusters = binary_data["clusters"]
        regions = binary_data["regions"]
        n_recs = binary_data["n_recs"]

        for i in range(n_recs - 5, n_recs):
            w = meta_json["wines"][i]
            assert int(scores[i]) == w["points"], f"Index {i}: score {scores[i]} != meta points {w['points']}"
            assert abs(float(prices[i]) - w["price"]) < 0.01, f"Index {i}: price {prices[i]} != meta price {w['price']}"
            assert int(clusters[i]) == w["cluster_id"], f"Index {i}: cluster {clusters[i]} != meta cluster_id {w['cluster_id']}"
            assert int(regions[i]) == w["region_id"], f"Index {i}: region {regions[i]} != meta region_id {w['region_id']}"

    def test_full_dataset_vectorized_consistency(self, binary_data, meta_json):
        """Adversarial stress-test: Check all 129,971 records in vectorized fashion."""
        scores = binary_data["scores"]
        prices = binary_data["prices"]
        clusters = binary_data["clusters"]
        regions = binary_data["regions"]

        meta_points = np.array([w["points"] for w in meta_json["wines"]], dtype=np.int32)
        meta_prices = np.array([w["price"] for w in meta_json["wines"]], dtype=np.float32)
        meta_clusters = np.array([w["cluster_id"] for w in meta_json["wines"]], dtype=np.uint16)
        meta_regions = np.array([w["region_id"] for w in meta_json["wines"]], dtype=np.uint16)

        assert np.array_equal(scores.astype(np.int32), meta_points), "Score array does not match meta points array"
        assert np.allclose(prices, meta_prices, atol=1e-2), "Price array does not match meta prices array"
        assert np.array_equal(clusters, meta_clusters), "Cluster array does not match meta clusters array"
        assert np.array_equal(regions, meta_regions), "Region array does not match meta regions array"
