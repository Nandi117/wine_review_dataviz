"""
data_pipeline/umap_model.py

Feature 6: Intra-Cluster 3D UMAP Dimensionality Reduction.
Projects dense embeddings into 3D internal micro coordinates normalized within unit sphere ||r|| <= 1.0.

Guarantees:
- Output coordinates strictly have shape (N, 3) and dtype float32.
- Centered at (0, 0, 0) per cluster (or globally if cluster_ids is None).
- Strictly bounded within unit sphere ||r|| <= margin <= 1.00001 (default margin=0.95).
- Compatible with Frontend Conical Spiral geometry layout (PROJECT.md § Conical Geometry Contract).
"""

from __future__ import annotations

import logging
from typing import Optional, Union

import numpy as np
from sklearn.decomposition import TruncatedSVD

from data_pipeline.config import CLUSTERING_RANDOM_STATE

logger = logging.getLogger(__name__)


def normalize_to_unit_sphere(
    coords: np.ndarray,
    margin: float = 0.95,
    cluster_ids: Optional[np.ndarray] = None,
) -> np.ndarray:
    """
    Centers coordinates and scales them strictly within the unit sphere ||r|| <= 1.0.
    Ensures max radius is <= margin <= 1.00001.

    If cluster_ids is provided, normalizes each cluster independently around origin (0, 0, 0).
    If cluster_ids is None, normalizes all coordinates globally.

    Args:
        coords: (N, 3) coordinates array.
        margin: Maximum radius margin strictly <= 1.0 (default: 0.95).
        cluster_ids: Optional (N,) macro cluster assignments.

    Returns:
        scaled: (N, 3) float32 coordinates array strictly bounded within ||r|| <= 1.0.
    """
    coords = np.asarray(coords, dtype=np.float32)
    assert coords.ndim == 2 and coords.shape[1] == 3, f"Expected (N, 3), got {coords.shape}"

    n_samples = coords.shape[0]
    if n_samples == 0:
        return np.zeros((0, 3), dtype=np.float32)

    # Sanitize any non-finite values safely
    if not np.isfinite(coords).all():
        coords = np.nan_to_num(coords, nan=0.0, posinf=1.0, neginf=-1.0)

    if cluster_ids is None:
        centered = coords - np.mean(coords, axis=0, keepdims=True)
        radii = np.linalg.norm(centered, axis=1)
        max_r = float(np.max(radii))
        scaled = centered * (margin / max_r) if max_r > 0 else centered
        return scaled.astype(np.float32)
    else:
        c_arr = np.asarray(cluster_ids)
        out = np.zeros_like(coords, dtype=np.float32)
        unique_c = np.unique(c_arr)

        for c in unique_c:
            mask = c_arr == c
            sub = coords[mask]
            if len(sub) == 0:
                continue
            sub_c = sub - np.mean(sub, axis=0, keepdims=True)
            radii = np.linalg.norm(sub_c, axis=1)
            max_r = float(np.max(radii))
            out[mask] = (sub_c * (margin / max_r) if max_r > 0 else sub_c).astype(np.float32)

        return out


def compute_intra_cluster_umap(
    embeddings: np.ndarray,
    cluster_ids: Optional[np.ndarray] = None,
    n_components: int = 3,
    n_neighbors: int = 15,
    min_dist: float = 0.1,
    metric: str = "cosine",
    margin: float = 0.95,
    random_state: int = CLUSTERING_RANDOM_STATE,
    n_epochs: int = 50,
    pre_reduce_dim: int = 64,
    method: str = "global_partition",
) -> np.ndarray:
    """
    Fits UMAP on embedding vectors to project each review into 3D internal coordinates.
    Normalizes coordinates strictly within the unit sphere ||r|| <= 1.0.

    Args:
        embeddings: Dense semantic feature vectors of shape (N, D).
        cluster_ids: Optional macro cluster assignment array of shape (N,).
        n_components: Target coordinate dimensions (strictly 3).
        n_neighbors: UMAP graph local neighborhood size (default: 15).
        min_dist: UMAP minimum point separation distance (default: 0.1).
        metric: Distance metric for high-dimensional space ('cosine' or 'euclidean').
        margin: Maximum radius bounding margin strictly <= 1.0 (default: 0.95).
        random_state: Deterministic random seed.
        n_epochs: UMAP SGD optimization iterations (default: 50).
        pre_reduce_dim: Dimension for SVD pre-compression if D > 64.
        method: 'global_partition' (fast single-pass) or 'per_cluster' (independent manifolds).

    Returns:
        positions: float32 array of shape (N, 3) strictly within ||r|| <= 1.0.
    """
    X = np.asarray(embeddings, dtype=np.float32)
    N, D = X.shape

    if N == 0:
        return np.zeros((0, 3), dtype=np.float32)

    # Edge case 1: Already 3D
    if D == 3:
        return normalize_to_unit_sphere(X, margin=margin, cluster_ids=cluster_ids)

    # Edge case 2: Degenerate small sample (< 5 rows)
    if N < 5:
        coords = np.zeros((N, 3), dtype=np.float32)
        coords[:, : min(3, D)] = X[:, : min(3, D)]
        return normalize_to_unit_sphere(coords, margin=margin, cluster_ids=cluster_ids)

    # SVD pre-compression if dimension is high (>64D)
    if D > pre_reduce_dim and N > pre_reduce_dim:
        logger.info("Pre-reducing embeddings with SVD (%dD -> %dD)...", D, pre_reduce_dim)
        svd = TruncatedSVD(n_components=pre_reduce_dim, random_state=random_state)
        X_in = svd.fit_transform(X)
    else:
        X_in = X

    actual_k = max(2, min(n_neighbors, N - 1))
    actual_epochs = max(20, min(n_epochs, 200))

    try:
        import umap

        if method == "per_cluster" and cluster_ids is not None:
            logger.info(
                "Computing UMAP per-cluster for %d clusters...",
                len(np.unique(cluster_ids)),
            )
            c_arr = np.asarray(cluster_ids)
            coords = np.zeros((N, 3), dtype=np.float32)

            for c in np.unique(c_arr):
                mask = c_arr == c
                sub_X = X_in[mask]
                sub_N = len(sub_X)

                if sub_N < 5:
                    sub_coords = np.zeros((sub_N, 3), dtype=np.float32)
                    sub_coords[:, : min(3, sub_X.shape[1])] = sub_X[:, : min(3, sub_X.shape[1])]
                else:
                    sub_k = max(2, min(actual_k, sub_N - 1))
                    reducer = umap.UMAP(
                        n_components=3,
                        n_neighbors=sub_k,
                        min_dist=min_dist,
                        metric=metric,
                        n_epochs=actual_epochs,
                        random_state=random_state,
                        init="random",
                        low_memory=True,
                    )
                    sub_coords = reducer.fit_transform(sub_X)

                coords[mask] = sub_coords

        else:
            # Default: Global partition
            logger.info("Fitting global UMAP on %d records...", N)
            reducer = umap.UMAP(
                n_components=3,
                n_neighbors=actual_k,
                min_dist=min_dist,
                metric=metric,
                n_epochs=actual_epochs,
                random_state=random_state,
                init="random",
                low_memory=True,
            )
            coords = reducer.fit_transform(X_in)

    except Exception as e:
        logger.warning("UMAP fitting encountered '%s'. Falling back to TruncatedSVD(3).", e)
        actual_comp = min(3, X_in.shape[1], N - 1)
        if actual_comp >= 1:
            svd = TruncatedSVD(n_components=actual_comp, random_state=random_state)
            coords = svd.fit_transform(X_in)
            if coords.shape[1] < 3:
                pad = np.zeros((N, 3 - coords.shape[1]), dtype=np.float32)
                coords = np.hstack([coords, pad])
        else:
            coords = np.zeros((N, 3), dtype=np.float32)

    return normalize_to_unit_sphere(coords, margin=margin, cluster_ids=cluster_ids)
