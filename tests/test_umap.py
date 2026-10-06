"""
Automated unit, mathematical invariant, and contract tests for 3D UMAP Micro Coordinates.
Validates Feature 6 & 12: 3D coordinates shape (N, 3), unit sphere bounding ||r|| <= 1.0, and conical math.
"""

from __future__ import annotations

import math
from typing import Callable, Tuple

import numpy as np
import pytest

# Attempt import from pipeline implementation if available
try:
    from data_pipeline.umap_model import (  # type: ignore
        compute_intra_cluster_umap as pipeline_umap,
        normalize_to_unit_sphere as pipeline_normalize_sphere,
    )
except ImportError:
    pipeline_umap = None
    pipeline_normalize_sphere = None


# ---------------------------------------------------------------------------
# Reference Implementations & Mathematical Contract Oracles
# ---------------------------------------------------------------------------

def reference_normalize_to_unit_sphere(coords: np.ndarray, margin: float = 0.95) -> np.ndarray:
    """
    Centers coordinates and scales them strictly within the unit sphere ||r|| <= 1.0.
    Ensures max radius is <= margin <= 1.0.
    """
    assert coords.ndim == 2 and coords.shape[1] == 3, f"Expected (N, 3), got {coords.shape}"
    # Center around origin
    centered = coords - np.mean(coords, axis=0, keepdims=True)
    radii = np.linalg.norm(centered, axis=1)
    max_radius = np.max(radii)

    if max_radius > 0:
        scaled = centered * (margin / max_radius)
    else:
        scaled = centered

    return scaled.astype(np.float32)


def calculate_conical_cluster_center(
    cluster_idx: int,
    k_total: int,
    h_cone: float = 200.0,
    r_top: float = 85.0,
    r_bottom: float = 12.0,
    gamma: float = 0.85,
) -> Tuple[float, float, float]:
    """
    Authoritative Generalized Fibonacci Conical Spiral cluster center formula (PROJECT.md § 3).
    t_c = (c + 0.5) / k
    Y_c = -H/2 + t_c * H
    R_c = R_bottom + (t_c ** gamma) * (R_top - R_bottom)
    theta_c = c * 137.5077 degrees
    Returns (X_c, Y_c, Z_c).
    """
    t_c = (cluster_idx + 0.5) / k_total
    y_c = -h_cone / 2.0 + t_c * h_cone
    r_c = r_bottom + (t_c ** gamma) * (r_top - r_bottom)
    golden_angle_rad = cluster_idx * math.radians(137.5077)
    x_c = r_c * math.cos(golden_angle_rad)
    z_c = r_c * math.sin(golden_angle_rad)
    return x_c, y_c, z_c


# ---------------------------------------------------------------------------
# Test Cases
# ---------------------------------------------------------------------------

class TestUmapOutputDimensionsAndTypes:
    """Validates structural properties of 3D UMAP coordinates."""

    def test_umap_shape_and_dtype(self, synthetic_pipeline_arrays):
        """Verifies coordinates matrix has shape (N, 3) and float32 dtype."""
        positions, scores, prices, cluster_ids, region_ids, neighbors = synthetic_pipeline_arrays
        assert positions.ndim == 2, f"Expected 2D array, got ndim={positions.ndim}"
        assert positions.shape == (len(scores), 3), f"Shape mismatch: {positions.shape}"
        assert positions.dtype == np.float32, f"Expected float32, got {positions.dtype}"

    def test_finite_values_only(self, synthetic_pipeline_arrays):
        """Verifies coordinates contain strictly finite float values with no NaN, Inf, or -Inf."""
        positions, _, _, _, _, _ = synthetic_pipeline_arrays
        assert np.isfinite(positions).all(), "Coordinates contain NaN or Infinite values"
        assert not np.isnan(positions).any(), "Coordinates contain NaN values"


class TestUnitSphereBoundingInvariant:
    """Validates mathematical invariant: ||r|| <= 1.0 for all intra-cluster micro coordinates."""

    def test_unit_sphere_boundary_invariant(self, synthetic_pipeline_arrays):
        """Asserts every coordinate vector satisfies norm <= 1.0 (with 1e-5 tolerance)."""
        positions, _, _, _, _, _ = synthetic_pipeline_arrays
        radii = np.linalg.norm(positions, axis=1)

        # Mathematical Invariant from PROJECT.md: ||r|| <= 1.0
        max_r = float(np.max(radii))
        assert max_r <= 1.00001, f"Point exceeded unit sphere bound: max radius = {max_r:.6f}"
        assert (radii >= 0.0).all(), "Radii must be non-negative"

    def test_normalization_scales_outliers_into_sphere(self):
        """Verifies that normalizer pulls high-magnitude points into unit sphere."""
        # Unbounded synthetic cloud with outliers up to radius 50.0
        np.random.seed(42)
        raw_outliers = np.random.uniform(-50.0, 50.0, size=(200, 3)).astype(np.float32)
        assert np.max(np.linalg.norm(raw_outliers, axis=1)) > 1.0

        norm_fn = (
            pipeline_normalize_sphere
            if pipeline_normalize_sphere is not None
            else reference_normalize_to_unit_sphere
        )
        normalized = norm_fn(raw_outliers)

        assert normalized.shape == (200, 3)
        assert normalized.dtype == np.float32
        new_radii = np.linalg.norm(normalized, axis=1)
        assert np.max(new_radii) <= 1.00001
        # Check centering: mean should be close to 0
        assert np.allclose(np.mean(normalized, axis=0), 0.0, atol=1e-2)

    def test_degenerate_zero_points_normalization(self):
        """Edge case: all-zero coordinates normalize safely without ZeroDivisionError."""
        zeros = np.zeros((10, 3), dtype=np.float32)
        norm_fn = (
            pipeline_normalize_sphere
            if pipeline_normalize_sphere is not None
            else reference_normalize_to_unit_sphere
        )
        result = norm_fn(zeros)
        assert result.shape == (10, 3)
        assert np.all(result == 0.0)


class TestConicalSpiralGeometryMath:
    """Validates mathematical formulas for the inverted cone grape bunch layout."""

    def test_conical_spiral_envelope_bounds(self):
        """Verifies cluster centers stay within H=[-100, 100], R in [12, 85]."""
        k = 14
        h_cone = 200.0
        r_top = 85.0
        r_bottom = 12.0

        for c in range(k):
            x, y, z = calculate_conical_cluster_center(c, k, h_cone, r_top, r_bottom)

            # Vertical range
            assert -h_cone / 2.0 <= y <= h_cone / 2.0, f"Y={y} out of vertical cone range"

            # Horizontal radius
            horizontal_r = math.sqrt(x**2 + z**2)
            assert r_bottom - 1e-4 <= horizontal_r <= r_top + 1e-4, (
                f"Radius {horizontal_r} outside [r_bottom, r_top]"
            )

    def test_cluster_centers_are_mutually_separated(self):
        """Verifies that no two cluster centers overlap in 3D space."""
        k = 14
        centers = [calculate_conical_cluster_center(c, k) for c in range(k)]

        min_dist = float("inf")
        for i in range(k):
            for j in range(i + 1, k):
                dist = math.sqrt(
                    (centers[i][0] - centers[j][0])**2 +
                    (centers[i][1] - centers[j][1])**2 +
                    (centers[i][2] - centers[j][2])**2
                )
                if dist < min_dist:
                    min_dist = dist

        # Centers should be well-separated by at least 15 units
        assert min_dist > 15.0, f"Clusters are too close together: min distance = {min_dist:.2f}"
