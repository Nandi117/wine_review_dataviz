"""
Prototype implementation of data_pipeline/neighbors.py to verify all invariants and performance.
"""
from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from sklearn.metrics.pairwise import cosine_distances

logger = logging.getLogger(__name__)

# Default hyper-parameters
DEFAULT_K_NEIGHBORS = 5
SMALL_DATASET_THRESHOLD = 2048


def calculate_bezier_control_point(
    p_source: Tuple[float, float, float],
    p_target: Tuple[float, float, float],
    h_arch: float = 18.0,
    eps: float = 1e-6,
) -> Tuple[float, float, float]:
    """
    Authoritative 3D Bezier Spline arching formula from PROJECT.md:
    M = (P_source + P_target) / 2
    r_hat = (M_x, 0, M_z) / sqrt(M_x^2 + M_z^2 + eps)
    CP = M + h_arch * r_hat
    """
    mx = (p_source[0] + p_target[0]) / 2.0
    my = (p_source[1] + p_target[1]) / 2.0
    mz = (p_source[2] + p_target[2]) / 2.0

    radial_len = math.sqrt(mx * mx + mz * mz + eps)
    rx = mx / radial_len
    rz = mz / radial_len

    cpx = mx + h_arch * rx
    cpy = my
    cpz = mz + h_arch * rz
    return float(cpx), float(cpy), float(cpz)


def find_budget_dupes(
    wine_idx: int,
    prices: np.ndarray,
    neighbors: np.ndarray,
    min_price_diff: float = 0.0,
) -> List[Tuple[int, float]]:
    """
    Finds cheaper sensory twins ('budget dupes') for a given wine record.
    Returns list of (twin_index, twin_price) sorted by price ascending.
    """
    target_price = float(prices[wine_idx])
    twin_indices = neighbors[wine_idx]
    
    dupes = []
    for idx in twin_indices:
        p = float(prices[idx])
        if (target_price - p) > min_price_diff:
            dupes.append((int(idx), p))
            
    dupes.sort(key=lambda item: item[1])
    return dupes


def _clean_and_deduplicate_neighbors(
    raw_neighbors: np.ndarray,
    n_records: int,
    k_neighbors: int,
) -> np.ndarray:
    """
    Post-processes raw candidate indices:
    1. Excludes self-index (i).
    2. Drops negative/invalid/out-of-bounds indices.
    3. Guarantees strictly distinct indices.
    4. Backfills from dataset if candidates are insufficient.
    5. Formats as uint32 array of shape (N, k_neighbors).
    """
    output = np.zeros((n_records, k_neighbors), dtype=np.uint32)

    for i in range(n_records):
        row = raw_neighbors[i]
        selected: List[int] = []
        seen = {i}  # Exclude self

        for cand in row:
            c = int(cand)
            if 0 <= c < n_records and c not in seen:
                selected.append(c)
                seen.add(c)
                if len(selected) == k_neighbors:
                    break

        if len(selected) < k_neighbors:
            for fallback in range(n_records):
                if fallback not in seen:
                    selected.append(fallback)
                    seen.add(fallback)
                    if len(selected) == k_neighbors:
                        break

        output[i] = selected

    return output


def _compute_twins_exact(
    embeddings: np.ndarray,
    k_neighbors: int = DEFAULT_K_NEIGHBORS,
) -> np.ndarray:
    """Exact pairwise cosine distance for small datasets (N <= SMALL_DATASET_THRESHOLD)."""
    n = len(embeddings)
    assert n > k_neighbors, f"Sample size {n} must be greater than k={k_neighbors}"

    dist_matrix = cosine_distances(embeddings, embeddings)
    np.fill_diagonal(dist_matrix, np.inf)

    # Sort indices by ascending distance
    sorted_indices = np.argsort(dist_matrix, axis=1)[:, :k_neighbors]
    return sorted_indices.astype(np.uint32)


def _compute_twins_pynndescent(
    embeddings: np.ndarray,
    k_neighbors: int = DEFAULT_K_NEIGHBORS,
    random_state: int = 42,
    n_jobs: int = -1,
) -> np.ndarray:
    """Scalable approximate nearest neighbor search via PyNNDescent for large N."""
    import pynndescent

    n = len(embeddings)
    # Query extra candidates to account for self and possible duplicates
    n_candidates = min(n, max(k_neighbors + 10, k_neighbors * 2))

    index = pynndescent.NNDescent(
        embeddings,
        metric="cosine",
        n_neighbors=n_candidates,
        random_state=random_state,
        n_jobs=n_jobs,
    )
    raw_indices = index.neighbor_graph[0]
    return _clean_and_deduplicate_neighbors(raw_indices, n, k_neighbors)


def _compute_twins_batched(
    embeddings: np.ndarray,
    k_neighbors: int = DEFAULT_K_NEIGHBORS,
    batch_size: int = 4096,
) -> np.ndarray:
    """Exact batched dot product on L2-normalized embeddings."""
    n = len(embeddings)
    assert n > k_neighbors, f"Sample size {n} must be greater than k={k_neighbors}"

    # L2 normalize
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    norm_embeddings = (embeddings / norms).astype(np.float32)

    raw_candidates = np.zeros((n, k_neighbors + 5), dtype=np.int64)

    for start_idx in range(0, n, batch_size):
        end_idx = min(start_idx + batch_size, n)
        batch = norm_embeddings[start_idx:end_idx]
        sim = np.dot(batch, norm_embeddings.T)

        for local_i in range(end_idx - start_idx):
            global_i = start_idx + local_i
            sim[local_i, global_i] = -np.inf

        n_top = min(n - 1, k_neighbors + 5)
        top_part = np.argpartition(sim, -n_top, axis=1)[:, -n_top:]
        row_indices = np.arange(end_idx - start_idx)[:, None]
        part_sims = sim[row_indices, top_part]
        sorted_order = np.argsort(-part_sims, axis=1)
        raw_candidates[start_idx:end_idx] = np.take_along_axis(top_part, sorted_order, axis=1)

    return _clean_and_deduplicate_neighbors(raw_candidates, n, k_neighbors)


def compute_sensory_twins(
    embeddings: np.ndarray,
    k_neighbors: int = DEFAULT_K_NEIGHBORS,
    algorithm: str = "auto",
    random_state: int = 42,
    batch_size: int = 4096,
    n_jobs: int = -1,
) -> np.ndarray:
    """
    Computes top-k nearest neighbors via Cosine Similarity over semantic embeddings.

    Guarantees:
    - Output shape is strictly (N, k_neighbors).
    - Output dtype is strictly uint32 (prevents overflow for N > 65,535).
    - Strictly NO self-loops: n_{i, m} != i for all i, m.
    - Strictly distinct neighbor indices: |set(n_i)| == k_neighbors.
    - All neighbor indices in [0, N-1].

    Parameters:
        embeddings: Array of shape (N, D) representing wine semantic vectors.
        k_neighbors: Number of nearest neighbors to compute (default: 5).
        algorithm: 'auto', 'pynndescent', 'exact', or 'batched'.
        random_state: Random seed for reproducible graph construction.
        batch_size: Batch size for batched matrix multiplication.
        n_jobs: Parallel CPU jobs for index building.

    Returns:
        np.ndarray: Matrix of shape (N, k_neighbors) with dtype uint32.
    """
    n = len(embeddings)
    if n <= k_neighbors:
        raise ValueError(f"Sample size {n} must be strictly greater than k_neighbors={k_neighbors}")

    if algorithm == "exact" or (algorithm == "auto" and n <= SMALL_DATASET_THRESHOLD):
        return _compute_twins_exact(embeddings, k_neighbors=k_neighbors)

    if algorithm == "pynndescent" or algorithm == "auto":
        try:
            return _compute_twins_pynndescent(
                embeddings,
                k_neighbors=k_neighbors,
                random_state=random_state,
                n_jobs=n_jobs,
            )
        except ImportError:
            logger.warning("pynndescent not installed; falling back to batched dot product.")
            return _compute_twins_batched(embeddings, k_neighbors=k_neighbors, batch_size=batch_size)

    if algorithm == "batched":
        return _compute_twins_batched(embeddings, k_neighbors=k_neighbors, batch_size=batch_size)

    raise ValueError(f"Unknown algorithm '{algorithm}'. Choose from 'auto', 'pynndescent', 'exact', 'batched'.")
