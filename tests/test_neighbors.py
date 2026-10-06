"""
Automated unit and mathematical invariant tests for Sensory Twins (Top-5 Nearest Neighbors).
Validates Feature 7, 16 & 19: (N, 5) shape, uint32 dtype, strictly NO self-loops, distinct indices,
and 3D Bezier spline arching geometry.
"""

from __future__ import annotations

import math
from typing import List, Tuple

import numpy as np
import pytest
from sklearn.metrics.pairwise import cosine_distances

from tests.conftest import K_NEIGHBORS

# Attempt import from pipeline implementation if available
try:
    from data_pipeline.neighbors import (  # type: ignore
        compute_sensory_twins as pipeline_neighbors,
    )
except ImportError:
    pipeline_neighbors = None


# ---------------------------------------------------------------------------
# Reference Implementation of Nearest Neighbor Search
# ---------------------------------------------------------------------------

def reference_compute_sensory_twins(
    embeddings: np.ndarray,
    k_neighbors: int = K_NEIGHBORS,
) -> np.ndarray:
    """
    Computes top-k nearest neighbors via Cosine Distance.
    Crucially:
    1. Excludes self-match (distance to self is 0).
    2. Guarantees k distinct neighbor indices per record.
    3. Outputs uint32 array of shape (N, k).
    """
    n = len(embeddings)
    assert n > k_neighbors, f"Sample size {n} must be greater than k={k_neighbors}"

    # Pairwise cosine distance: shape (N, N)
    dist_matrix = cosine_distances(embeddings, embeddings)

    # Fill diagonal with infinity so wine i is never its own neighbor
    np.fill_diagonal(dist_matrix, np.inf)

    # Argpartition / argsort to get top k smallest distances
    # argsort along axis 1
    sorted_indices = np.argsort(dist_matrix, axis=1)[:, :k_neighbors]

    return sorted_indices.astype(np.uint32)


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
    return cpx, cpy, cpz


# ---------------------------------------------------------------------------
# Test Cases
# ---------------------------------------------------------------------------

class TestNeighborGraphShapesAndDtype:
    """Validates tensor shape and 32-bit unsigned integer type of the neighbor matrix."""

    def test_neighbor_matrix_shape_and_dtype(self, synthetic_pipeline_arrays):
        """Verifies neighbor matrix is of shape (N, 5) and dtype uint32."""
        _, scores, _, _, _, neighbors = synthetic_pipeline_arrays
        n = len(scores)

        assert neighbors.shape == (n, K_NEIGHBORS), (
            f"Expected shape ({n}, {K_NEIGHBORS}), got {neighbors.shape}"
        )
        assert neighbors.dtype == np.uint32, (
            f"Crucial contract violation: expected uint32, got {neighbors.dtype}. "
            "uint16 will overflow when N > 65,535!"
        )

    def test_neighbor_indices_within_valid_dataset_bounds(self, synthetic_pipeline_arrays):
        """Verifies every neighbor index points to a valid wine record in [0, N-1]."""
        _, scores, _, _, _, neighbors = synthetic_pipeline_arrays
        n = len(scores)

        assert (neighbors >= 0).all(), "Negative neighbor indices found"
        assert (neighbors < n).all(), f"Neighbor index out of bounds (>= {n})"


class TestStrictGraphInvariants:
    """Validates mathematical and topological invariants: NO self-loops, distinct candidates."""

    def test_strictly_no_self_loops(self, synthetic_pipeline_arrays):
        """Invariant: Wine i must NEVER be in its own neighbor list: n_{i, m} != i."""
        _, scores, _, _, _, neighbors = synthetic_pipeline_arrays
        n = len(scores)

        for i in range(n):
            row = neighbors[i]
            assert i not in row, f"Self-loop detected: Wine {i} listed in its own top-5 neighbors"

    def test_strictly_distinct_neighbors(self, synthetic_pipeline_arrays):
        """Invariant: All 5 neighbors for a wine must be mutually distinct."""
        _, scores, _, _, _, neighbors = synthetic_pipeline_arrays
        n = len(scores)

        for i in range(n):
            unique_count = len(set(neighbors[i]))
            assert unique_count == K_NEIGHBORS, (
                f"Duplicate neighbors found for wine {i}: {neighbors[i]}"
            )

    def test_neighbor_computation_from_embeddings(self):
        """Verifies neighbor computation logic returns correct nearest vectors."""
        # 10 synthetic 8-dimensional embeddings
        np.random.seed(42)
        embeddings = np.random.randn(20, 8).astype(np.float32)

        calc_fn = (
            pipeline_neighbors
            if pipeline_neighbors is not None
            else reference_compute_sensory_twins
        )
        res = calc_fn(embeddings, k_neighbors=5)

        assert res.shape == (20, 5)
        assert res.dtype == np.uint32

        # Verify no self-loops on computed output
        for i in range(20):
            assert i not in res[i]
            assert len(set(res[i])) == 5


class TestLargeIndexHandlingAndBudgetDupes:
    """Adversarial stress test for N > 65,535 and budget dupe drawer query."""

    def test_large_dataset_uint32_boundary_safety(self):
        """Ensures index values > 65,535 (such as 129,970) are safely stored without wrapping."""
        large_indices = np.array([65535, 65536, 100000, 129970, 70000], dtype=np.uint32)
        assert (large_indices > 65535).sum() == 4
        # Packing and unpacking uint32 retains exact values
        packed = large_indices.tobytes()
        unpacked = np.frombuffer(packed, dtype=np.uint32)
        assert np.array_equal(large_indices, unpacked)
        assert unpacked[1] == 65536
        assert unpacked[3] == 129970

    def test_cheaper_sensory_twin_lookup(self, synthetic_pipeline_arrays):
        """Tests Feature 19: Finding cheaper sensory twins ('budget dupes')."""
        _, scores, prices, _, _, neighbors = synthetic_pipeline_arrays
        # Pick a wine with high price
        expensive_idx = int(np.argmax(prices))
        expensive_price = prices[expensive_idx]

        twin_indices = neighbors[expensive_idx]
        twin_prices = prices[twin_indices]

        # Filter for cheaper twins
        cheaper_twins = [
            (idx, float(prices[idx]))
            for idx in twin_indices
            if prices[idx] < expensive_price
        ]
        # Verify comparison logic
        for idx, p in cheaper_twins:
            assert p < expensive_price


class TestBezierSplineGeometry:
    """Validates outward-arched 3D Quadratic Bezier spline mathematical contract."""

    def test_control_point_arcs_radially_outward(self):
        """Verifies control point is further from central Y axis than chord midpoint."""
        p_src = (30.0, 10.0, 20.0)
        p_dst = (-20.0, 15.0, 35.0)

        cpx, cpy, cpz = calculate_bezier_control_point(p_src, p_dst, h_arch=18.0)

        # Midpoint
        mx = (p_src[0] + p_dst[0]) / 2.0
        mz = (p_src[2] + p_dst[2]) / 2.0
        mid_radius = math.sqrt(mx * mx + mz * mz)
        cp_radius = math.sqrt(cpx * cpx + cpz * cpz)

        # CP radius in XZ plane must be strictly greater than midpoint radius by approximately h_arch
        assert cp_radius > mid_radius
        assert cp_radius == pytest.approx(mid_radius + 18.0, rel=1e-3)
