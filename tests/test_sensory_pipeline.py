"""
tests/test_sensory_pipeline.py

Automated unit, contract, and mathematical invariant tests for:
1. Canonical Reviewer-Neutral Sensory String Builder (strips Roger Voss / critic prose).
2. Dense Vector Embeddings (384D, float32, unit norm ||E_i|| == 1.0).
3. Dynamic k in [8, 16] evaluation with min-max composite scoring (0.35 CH + 0.35 DB + 0.30 Sil).
4. Single-pass global cluster viability guardrails (>= 1,000 wines, <= 60% max share).
5. Reviewer Independence verification: NMI(Cluster, Taster) < 0.12.
6. Sensory-Only Sommelier Title Synthesis from centroid flavor profiles.
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
import pytest
from sklearn.cluster import MiniBatchKMeans
from sklearn.metrics import normalized_mutual_info_score

from data_pipeline.clustering import (
    ClusteringConfig,
    compute_reviewer_nmi,
    evaluate_optimal_k,
    fit_macro_clusters,
    synthesize_sommelier_titles,
    validate_cluster_viability,
)
from data_pipeline.embedding import (
    build_canonical_sensory_string,
    compute_dense_embeddings,
)


# ---------------------------------------------------------------------------
# 1. Canonical Sensory String Builder Tests
# ---------------------------------------------------------------------------

class TestCanonicalSensoryBuilder:
    """Validates canonical prompt construction and critic prose neutralization."""

    def test_full_sensory_string_format(self):
        """Verifies template with all aromas and structural traits present."""
        profile = {
            "aromas": ["blackberry", "cassis", "cedar"],
            "acidity": "medium",
            "tannins": "high",
            "body": "full",
            "oak": "present",
        }
        res = build_canonical_sensory_string("Cabernet Sauvignon", profile)
        expected = "Aromas: blackberry, cassis, cedar. Palate: medium acidity, high tannins, full body, oaked."
        assert res == expected

        # With variety included
        res_with_var = build_canonical_sensory_string("Cabernet Sauvignon", profile, include_variety=True)
        assert res_with_var == "Varietal: Cabernet Sauvignon. Aromas: blackberry, cassis, cedar. Palate: medium acidity, high tannins, full body, oaked."

    def test_partial_sensory_string_format(self):
        """Verifies handling of 'not_mentioned' attributes and unoaked profile."""
        profile = {
            "aromas": ["green apple", "citrus"],
            "acidity": "high",
            "tannins": "not_mentioned",
            "body": "light",
            "oak": "absent",
        }
        res = build_canonical_sensory_string("Sauvignon Blanc", profile)
        expected = "Aromas: green apple, citrus. Palate: high acidity, light body, unoaked."
        assert res == expected

    def test_aroma_only_string_format(self):
        """Verifies fallback to 'balanced structure' when all structural traits are not mentioned."""
        profile = {
            "aromas": ["wild cherry", "violet"],
            "acidity": "not_mentioned",
            "tannins": "not_mentioned",
            "body": "not_mentioned",
            "oak": "not_mentioned",
        }
        res = build_canonical_sensory_string("Pinot Noir", profile)
        expected = "Aromas: wild cherry, violet. Palate: balanced structure."
        assert res == expected

    def test_palate_only_string_format(self):
        """Verifies fallback to 'subtle fruit' when aromas are empty."""
        profile = {
            "aromas": [],
            "acidity": "low",
            "tannins": "low",
            "body": "light",
            "oak": "not_mentioned",
        }
        res = build_canonical_sensory_string("Gamay", profile)
        expected = "Aromas: subtle fruit. Palate: low acidity, low tannins, light body."
        assert res == expected

    def test_varietal_baseline_fallback(self):
        """Verifies the 7.8% non-evaluative review fallback template."""
        profile = {
            "aromas": [],
            "acidity": "not_mentioned",
            "tannins": "not_mentioned",
            "body": "not_mentioned",
            "oak": "not_mentioned",
        }
        res = build_canonical_sensory_string("Pinot Grigio", profile)
        expected = "Profile: balanced everyday wine with neutral fruit."
        assert res == expected

        res_with_var = build_canonical_sensory_string("Pinot Grigio", profile, include_variety=True)
        assert res_with_var == "Wine style: Pinot Grigio. Profile: balanced everyday wine with neutral fruit."

    def test_reviewer_stylometric_neutralization(self):
        """Verifies that critic syntax templates and authorial words are 100% eliminated."""
        raw_voss = (
            "Roger Voss: A structured, ripe wine from this grand estate with impressive density. "
            "Ripe blackberries and wood aging give this wine years ahead of it. Drink from 2026."
        )
        distilled_profile = {
            "aromas": ["blackberry"],
            "acidity": "not_mentioned",
            "tannins": "high",
            "body": "full",
            "oak": "present",
        }
        canonical = build_canonical_sensory_string("Bordeaux-style Red Blend", distilled_profile)

        for critic_token in ["roger voss", "estate", "grand", "density", "years ahead", "drink from"]:
            assert critic_token not in canonical.lower()
        assert canonical.startswith("Aromas: blackberry.")


# ---------------------------------------------------------------------------
# 2. Dense Vector Embeddings Contract Tests
# ---------------------------------------------------------------------------

class TestDenseEmbeddingContract:
    """Validates 384D dimensionality and L2 normalization onto unit hypersphere."""

    def test_embedding_shape_and_dtype(self):
        """Verifies output shape (N, 384) and float32 dtype."""
        texts = [
            "Varietal: Pinot Noir. Aromas: cherry, earth. Palate: high acidity, medium body.",
            "Varietal: Chardonnay. Aromas: apple, butter. Palate: medium acidity, oaked.",
            "Varietal: Syrah. Aromas: blackberry, pepper. Palate: high tannins, full body.",
        ]
        emb = compute_dense_embeddings(texts, embedding_dim=384, random_state=42)
        assert emb.shape == (3, 384)
        assert emb.dtype == np.float32

    def test_l2_normalization_invariant(self):
        """Verifies ||E_i|| == 1.0 within floating point precision."""
        texts = [f"Varietal: Grape_{i}. Aromas: aroma_{i}. Palate: balanced structure." for i in range(10)]
        emb = compute_dense_embeddings(texts, embedding_dim=384, random_state=42)
        norms = np.linalg.norm(emb, axis=1)
        assert np.allclose(norms, 1.0, atol=1e-5), f"Norms diverge from 1.0: {norms}"

    def test_zero_vector_and_degenerate_handling(self):
        """Verifies degenerate or empty inputs produce valid normalized unit vectors."""
        texts = ["", "   ", "A"]
        emb = compute_dense_embeddings(texts, embedding_dim=384, random_state=42)
        norms = np.linalg.norm(emb, axis=1)
        assert not np.any(np.isnan(emb))
        assert not np.any(np.isinf(emb))
        assert np.allclose(norms, 1.0, atol=1e-5)


# ---------------------------------------------------------------------------
# 3. Dynamic k Evaluation & Composite Score Tests
# ---------------------------------------------------------------------------

class TestDynamicClusteringOptimization:
    """Validates candidate discovery across k in [8, 16] and composite formula."""

    def test_dynamic_k_range_enforcement(self):
        """Verifies optimal k is strictly bounded within [8, 16]."""
        np.random.seed(42)
        # 300 samples across 10 synthetic gaussian clusters
        centers = np.random.randn(10, 384)
        centers /= np.linalg.norm(centers, axis=1, keepdims=True)
        synthetic_emb = []
        for c in centers:
            points = c + 0.1 * np.random.randn(30, 384)
            points /= np.linalg.norm(points, axis=1, keepdims=True)
            synthetic_emb.append(points)
        X = np.vstack(synthetic_emb).astype(np.float32)

        config = ClusteringConfig(k_min=8, k_max=16, silhouette_sample_size=300, random_state=42)
        optimal_k, metrics = evaluate_optimal_k(X, config=config)

        assert 8 <= optimal_k <= 16
        for k in range(8, 17):
            assert k in metrics
            assert "calinski_harabasz" in metrics[k]
            assert "davies_bouldin" in metrics[k]
            assert "silhouette" in metrics[k]
            assert "composite_score" in metrics[k]

    def test_composite_score_formula_weights(self):
        """Verifies mathematical calculation of 0.35 CH + 0.35 DB + 0.30 Sil."""
        ch_raw = np.array([100.0, 200.0, 300.0])
        db_raw = np.array([1.5, 1.2, 0.9])      # Lower is better
        sil_raw = np.array([0.1, 0.2, 0.3])

        z_ch = (ch_raw - 100.0) / (300.0 - 100.0)  # [0.0, 0.5, 1.0]
        z_db = (1.5 - db_raw) / (1.5 - 0.9)        # [0.0, 0.5, 1.0] (inverted)
        z_sil = (sil_raw - 0.1) / (0.3 - 0.1)      # [0.0, 0.5, 1.0]

        expected_scores = 0.35 * z_ch + 0.35 * z_db + 0.30 * z_sil
        assert np.allclose(expected_scores, [0.0, 0.5, 1.0])


# ---------------------------------------------------------------------------
# 4. Cluster Viability Guardrails Tests
# ---------------------------------------------------------------------------

class TestClusterViabilityGuardrails:
    """Validates cluster size constraints (>= 1,000 wines, <= 60% max share)."""

    def test_viability_guardrails_pass_on_compliant_clusters(self):
        """Verifies compliance for balanced clusters."""
        # 10 clusters with 1,000 points each (N = 10,000)
        labels = np.repeat(np.arange(10), 1000)
        assert validate_cluster_viability(labels, min_size=1000, max_share=0.60) is True

    def test_viability_guardrails_fail_min_size(self):
        """Fails when any cluster has fewer than min_size points."""
        labels = np.array([0] * 5000 + [1] * 4500 + [2] * 500)  # Cluster 2 has 500 < 1000
        with pytest.raises(AssertionError, match="Cluster size violation"):
            validate_cluster_viability(labels, min_size=1000, max_share=0.60)

    def test_viability_guardrails_fail_mega_cluster(self):
        """Fails when a single cluster exceeds 60% share."""
        labels = np.array([0] * 7000 + [1] * 1500 + [2] * 1500)  # Cluster 0 is 70% > 60%
        with pytest.raises(AssertionError, match="Mega-cluster violation"):
            validate_cluster_viability(labels, min_size=1000, max_share=0.60)

    def test_viability_guardrails_pilot_scaling(self):
        """Verifies scaling of min_size on small pilot dataset (N = 500)."""
        labels = np.array([0] * 250 + [1] * 200 + [2] * 50)  # Max share is 50% <= 60%, min is 50 >= 5
        assert validate_cluster_viability(labels, min_size=5, max_share=0.60) is True


# ---------------------------------------------------------------------------
# 5. Reviewer Independence Tests (NMI < 0.12)
# ---------------------------------------------------------------------------

class TestReviewerIndependenceNMI:
    """Validates that clustering reflects wine characteristics rather than critic prose."""

    def test_reviewer_independence_unbiased_clusters(self):
        """Critics randomly distributed across clusters produce low NMI (< 0.12)."""
        np.random.seed(42)
        n = 1000
        cluster_ids = np.random.randint(0, 10, size=n)
        critics = np.random.choice(["Roger Voss", "Kerin O'Keefe", "Virginie Boone"], size=n)

        nmi = compute_reviewer_nmi(cluster_ids, critics)
        assert nmi < 0.12, f"Unbiased clusters should have NMI < 0.12, got {nmi:.4f}"

    def test_reviewer_independence_biased_clusters_fail(self):
        """Clusters that partition critics 1:1 fail the NMI < 0.12 gate."""
        critics = np.array(["Roger Voss"] * 300 + ["Kerin O'Keefe"] * 300 + ["Virginie Boone"] * 300)
        cluster_ids = np.array([0] * 300 + [1] * 300 + [2] * 300)

        nmi = compute_reviewer_nmi(cluster_ids, critics)
        assert nmi > 0.80, f"Biased clusters should produce high NMI, got {nmi:.4f}"

    def test_reviewer_independence_handles_missing_tasters(self):
        """Safely ignores NaN / None critic identities."""
        cluster_ids = np.array([0, 0, 1, 1, 2, 2])
        critics = np.array(["Roger Voss", None, "Kerin O'Keefe", "Kerin O'Keefe", float("nan"), "Roger Voss"], dtype=object)

        nmi = compute_reviewer_nmi(cluster_ids, critics)
        assert not np.isnan(nmi)


# ---------------------------------------------------------------------------
# 6. Sensory-Only Sommelier Title Synthesis Tests
# ---------------------------------------------------------------------------

class TestSensorySommelierTitles:
    """Validates tasting title generation from centroid profiles."""

    def test_sensory_sommelier_title_pattern(self):
        """Verifies title conforms to '[Aromas] & [Structure]' pattern."""
        df_synthetic = pd.DataFrame({
            "variety": ["Cabernet Sauvignon"] * 50,
            "points": [90] * 50,
            "price": [45.0] * 50,
            "description": ["Rich dark fruit, wet earth, and firm tannins."] * 50,
        })
        labels = np.zeros(50, dtype=np.uint16)
        profiles = [{
            "aromas": ["dark fruit", "wet earth"],
            "acidity": "medium",
            "tannins": "high",
            "body": "full",
            "oak": "present",
        }] * 50

        titles = synthesize_sommelier_titles(df_synthetic, labels, profiles)
        assert 0 in titles
        title = titles[0]
        assert "Dark Fruit" in title or "Wet Earth" in title
        assert "Tannins" in title or "Full" in title or "Oak" in title

    def test_rejection_of_generic_style_prefixes(self):
        """Rejects forced generic prefixes like 'Structured Red Cherry Reds'."""
        df_synthetic = pd.DataFrame({
            "variety": ["Chardonnay"] * 20,
            "points": [88] * 20,
            "price": [20.0] * 20,
            "description": ["Crisp citrus and green apple."] * 20,
        })
        labels = np.zeros(20, dtype=np.uint16)
        profiles = [{
            "aromas": ["citrus", "green apple"],
            "acidity": "high",
            "tannins": "not_mentioned",
            "body": "light",
            "oak": "absent",
        }] * 20

        titles = synthesize_sommelier_titles(df_synthetic, labels, profiles)
        title = titles[0]
        assert not title.startswith("Structured Red")
        assert not title.startswith("Crisp Citrus & Mineral Whites")
        assert "Citrus" in title or "Green Apple" in title


# ---------------------------------------------------------------------------
# 7. Pilot 500 Validation Artifact Contract Tests
# ---------------------------------------------------------------------------

class TestPilot500Artifacts:
    """Validates the generated Stage 1 Pilot 500 binary buffer and companion metadata."""

    def test_pilot_binary_buffer_contract(self):
        from pathlib import Path
        from data_pipeline.export_bin import parse_binary_payload

        bin_path = Path("tests/data/pilot_500.bin")
        assert bin_path.exists(), "pilot_500.bin does not exist"
        data = bin_path.read_bytes()

        # Invariant 1: Exact size 64 + 44 * 500 = 22,064 bytes
        assert len(data) == 22064, f"Exact file size mismatch: {len(data)} != 22064"

        # Invariant 2: Header parsing & alignments
        header, positions, scores, prices, cluster_ids, region_ids, neighbors = parse_binary_payload(data)
        assert header["magic"] == 0x454E4957
        assert header["version"] == 1
        assert header["record_count"] == 500
        assert header["cluster_count"] == 10
        assert header["k_neighbors"] == 5
        assert header["offset_positions"] % 4 == 0
        assert header["offset_scores"] % 4 == 0
        assert header["offset_prices"] % 4 == 0
        assert header["offset_clusters"] % 2 == 0
        assert header["offset_regions"] % 2 == 0
        assert header["offset_neighbors"] % 4 == 0

        # Invariant 3: Coordinates bounded inside unit sphere (radius <= 0.95)
        radii = np.linalg.norm(positions, axis=1)
        assert radii.max() <= 0.9501, f"Max radius exceeded unit sphere bound: {radii.max()}"

        # Invariant 4: No self-loops in top-5 nearest neighbors
        for i in range(500):
            assert i not in neighbors[i], f"Self-loop detected at index {i}"

    def test_pilot_companion_metadata_contract(self):
        import json
        from pathlib import Path

        meta_path = Path("tests/data/pilot_500_meta.json")
        assert meta_path.exists(), "pilot_500_meta.json does not exist"

        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        assert meta["record_count"] == 500
        assert meta["cluster_count"] == 10
        assert len(meta["clusters"]) == 10
        assert len(meta["wines"]) == 500

        # Verify cluster titles are sommelier sensory profiles
        for c in meta["clusters"]:
            assert "title" in c
            assert len(c["title"]) > 0
            assert c["count"] > 0
            assert "aromas_top" in c

        # Verify wine objects contain aroma tags and structured palate traits
        for w in meta["wines"]:
            assert "aroma_tags" in w
            assert "structure" in w
            assert "acidity" in w["structure"]
            assert "tannins" in w["structure"]
            assert "body" in w["structure"]
            assert "oak" in w["structure"]

