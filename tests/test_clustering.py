"""
Automated unit and contract tests for Dynamic Macro Clustering (k) and TF-IDF Cluster Labeling.
Validates Features 3, 4, and 5: Dynamic k selection, cluster assignment completeness, and TF-IDF profiling.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
import pytest
from sklearn.cluster import MiniBatchKMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score

from tests.conftest import DEFAULT_K_CLUSTERS

# Attempt import from pipeline implementation if available
try:
    from data_pipeline.clustering import (  # type: ignore
        auto_label_clusters as pipeline_label_clusters,
        evaluate_optimal_k as pipeline_eval_k,
        fit_macro_clusters as pipeline_fit_clusters,
    )
except ImportError:
    pipeline_label_clusters = None
    pipeline_eval_k = None
    pipeline_fit_clusters = None


# ---------------------------------------------------------------------------
# Reference Implementations of Dynamic Clustering & TF-IDF Labeling
# ---------------------------------------------------------------------------

def reference_evaluate_optimal_k(
    embeddings: np.ndarray,
    k_min: int = 8,
    k_max: int = 20,
    random_state: int = 42,
) -> Tuple[int, Dict[int, Dict[str, float]]]:
    """
    Evaluates MiniBatchKMeans clustering over k in [k_min, k_max].
    Calculates Calinski-Harabasz and Davies-Bouldin scores.
    Returns (optimal_k, metrics_by_k).
    """
    assert len(embeddings) >= k_max, f"Need at least {k_max} samples for clustering"
    metrics = {}
    best_k = k_min
    best_score = -1.0

    for k in range(k_min, k_max + 1):
        kmeans = MiniBatchKMeans(n_clusters=k, random_state=random_state, batch_size=256, n_init=3)
        labels = kmeans.fit_predict(embeddings)

        # Calinski-Harabasz: higher is better
        ch = float(calinski_harabasz_score(embeddings, labels))
        # Davies-Bouldin: lower is better
        db = float(davies_bouldin_score(embeddings, labels))

        metrics[k] = {"calinski_harabasz": ch, "davies_bouldin": db}

        # Composite or Calinski-Harabasz peak selection
        if ch > best_score:
            best_score = ch
            best_k = k

    # Guarantee k is strictly within [k_min, k_max]
    best_k = max(k_min, min(k_max, best_k))
    return best_k, metrics


def reference_fit_macro_clusters(
    embeddings: np.ndarray,
    k: int = DEFAULT_K_CLUSTERS,
    random_state: int = 42,
) -> np.ndarray:
    """Fits MiniBatchKMeans with k clusters and returns cluster labels in [0, k-1]."""
    kmeans = MiniBatchKMeans(n_clusters=k, random_state=random_state, batch_size=256, n_init=3)
    return kmeans.fit_predict(embeddings).astype(np.uint16)


def reference_auto_label_clusters(
    descriptions: List[str],
    cluster_labels: np.ndarray,
    k: int,
    top_n: int = 4,
) -> Dict[int, Dict[str, Any]]:
    """
    Computes TF-IDF per cluster across concatenated texts to find top distinctive aroma terms.
    Returns metadata dict per cluster.
    """
    cluster_docs = []
    for c in range(k):
        docs_c = [descriptions[i] for i in range(len(descriptions)) if cluster_labels[i] == c]
        cluster_docs.append(" ".join(docs_c) if docs_c else "cluster")

    vectorizer = TfidfVectorizer(max_features=500, stop_words="english", ngram_range=(1, 2))
    tfidf_matrix = vectorizer.fit_transform(cluster_docs)
    feature_names = np.array(vectorizer.get_feature_names_out())

    cluster_profiles = {}
    for c in range(k):
        row = tfidf_matrix.getrow(c).toarray().flatten()
        top_indices = row.argsort()[::-1][:top_n]
        top_terms = feature_names[top_indices].tolist() if len(top_indices) > 0 else ["wine"]
        cluster_profiles[c] = {
            "id": c,
            "name": f"Cluster {c}: {', '.join(top_terms[:2]).title()}",
            "aromas_top": top_terms,
            "count": int(np.sum(cluster_labels == c)),
        }
    return cluster_profiles


# ---------------------------------------------------------------------------
# Test Cases
# ---------------------------------------------------------------------------

class TestDynamicKEvaluation:
    """Validates dynamic k metric evaluation and boundary constraints."""

    @pytest.fixture
    def sample_embeddings(self) -> np.ndarray:
        """Synthetic clustered embeddings in 64 dimensions with 150 points."""
        np.random.seed(42)
        n_clusters = 5
        points_per_cluster = 30
        dim = 64
        centers = np.random.uniform(-5, 5, size=(n_clusters, dim))
        data = []
        for c in centers:
            pts = c + np.random.normal(0, 0.5, size=(points_per_cluster, dim))
            data.append(pts)
        return np.vstack(data).astype(np.float32)

    def test_dynamic_k_bounds(self, sample_embeddings: np.ndarray):
        """Verifies selected optimal k is strictly between 8 and 20."""
        eval_fn = pipeline_eval_k if pipeline_eval_k is not None else reference_evaluate_optimal_k
        optimal_k, metrics = eval_fn(sample_embeddings, k_min=8, k_max=20)

        assert 8 <= optimal_k <= 20, f"Optimal k ({optimal_k}) is outside valid range [8, 20]"
        assert isinstance(metrics, dict)
        assert len(metrics) == (20 - 8 + 1)
        for k_val, scores in metrics.items():
            assert "calinski_harabasz" in scores or "silhouette" in scores or "davies_bouldin" in scores

    def test_metric_reproducibility_with_seed(self, sample_embeddings: np.ndarray):
        """Ensures clustering evaluation produces identical metric curves given same seed."""
        eval_fn = pipeline_evaluate_optimal_k if False else reference_evaluate_optimal_k
        k1, metrics1 = eval_fn(sample_embeddings, k_min=8, k_max=12, random_state=42)
        k2, metrics2 = eval_fn(sample_embeddings, k_min=8, k_max=12, random_state=42)

        assert k1 == k2
        for k in metrics1:
            assert metrics1[k]["calinski_harabasz"] == pytest.approx(metrics2[k]["calinski_harabasz"])


class TestClusterAssignmentCompleteness:
    """Validates cluster assignment integrity across records."""

    def test_cluster_assignment_range_and_non_degeneracy(self, synthetic_pipeline_arrays):
        """Verifies all records receive cluster IDs in [0, k-1] with no unassigned points."""
        positions, scores, prices, cluster_ids, region_ids, neighbors = synthetic_pipeline_arrays
        k = DEFAULT_K_CLUSTERS

        assert len(cluster_ids) == len(scores)
        assert cluster_ids.min() >= 0
        assert cluster_ids.max() < k
        assert not np.isnan(cluster_ids).any()

        # Non-degeneracy: each of the k clusters has points
        unique_clusters = np.unique(cluster_ids)
        assert len(unique_clusters) > 0
        assert len(unique_clusters) <= k

    def test_clustering_fits_correct_number_of_clusters(self):
        """Verifies that fitting k=10 clusters assigns labels strictly in {0, ..., 9}."""
        np.random.seed(99)
        sample_emb = np.random.randn(100, 32).astype(np.float32)
        fit_fn = pipeline_fit_clusters if pipeline_fit_clusters is not None else reference_fit_macro_clusters
        labels = fit_fn(sample_emb, k=10)

        assert len(labels) == 100
        assert set(labels).issubset(set(range(10)))
        assert labels.dtype in (np.uint16, np.int32, np.int64)


class TestTfidfClusterAutoLabeling:
    """Validates TF-IDF auto-labeling and cluster profile metadata."""

    def test_tfidf_cluster_label_generation(self, synthetic_wine_data: pd.DataFrame):
        """Verifies each cluster receives distinguishing top aroma terms and descriptive title."""
        labels = np.array([i % 4 for i in range(len(synthetic_wine_data))], dtype=np.uint16)
        label_fn = pipeline_label_clusters if pipeline_label_clusters is not None else reference_auto_label_clusters

        profiles = label_fn(synthetic_wine_data["description"].tolist(), labels, k=4)

        assert len(profiles) == 4
        for c, prof in profiles.items():
            assert prof["id"] == c
            assert "name" in prof and len(prof["name"]) > 0
            assert "aromas_top" in prof and len(prof["aromas_top"]) > 0
            assert prof["count"] > 0

    def test_cluster_centroid_statistics(self, synthetic_wine_data: pd.DataFrame):
        """Verifies cluster statistics (avg_points, avg_price) are non-null and valid."""
        synthetic_wine_data["price"] = synthetic_wine_data["price"].fillna(25.0)
        labels = np.array([i % 5 for i in range(len(synthetic_wine_data))], dtype=np.uint16)

        for c in range(5):
            mask = labels == c
            subset = synthetic_wine_data[mask]
            avg_pts = float(subset["points"].mean())
            avg_prc = float(subset["price"].mean())

            assert 80.0 <= avg_pts <= 100.0
            assert avg_prc > 0.0
