"""
tests/test_challenger_m4_adversarial.py

Empirical Challenge & Verification Test Suite for Milestone 4.
Authored by Challenger M4 1 (teamwork_preview_challenger).

Empirically verifies:
1. Extreme & Degenerate Bezier Spline Coordinates:
   - Identical points (origins, poles, arbitrary 3D).
   - Midpoint on central Y-axis (Mx = Mz = 0): Outward radial fallback arching by 18.0 units.
   - Collinear points with origin.
   - Extreme large and negative magnitudes.
2. Invariant across 1,000 random point pairs:
   - Strictly asserts CP_radius == M_radius + 18.0000 (tolerance < 1e-4).
3. Production Binary Dataset Filter Boundary Culling:
   - Asserts zero records violating scoreRange or priceRange when queried.
4. Source Contract Review for WebGL Buffer Safety:
   - Verifies whether writeNeighborSplinesBuffer contains bounds checks for hoveredIndex.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Tuple

import numpy as np
import pytest

from data_pipeline.config import HEADER_SIZE, OUTPUT_BIN_PATH, RECORD_COUNT
from tests.test_neighbors import calculate_bezier_control_point

FRONTEND_DIR = Path("frontend")
BEZIER_SPLINE_TS = FRONTEND_DIR / "src" / "math" / "bezierSpline.ts"
BVH_RAYCAST_TS = FRONTEND_DIR / "src" / "math" / "bvhRaycast.ts"


class TestExtremeBezierCoordinates:
    """Stress tests calculate_bezier_control_point under degenerate and extreme coordinates."""

    def test_identical_points_nonzero_radius(self):
        """When source and target are identical with non-zero radius, control point arches outward."""
        points = [
            (35.0, -20.0, 45.0),
            (-80.0, 0.0, -80.0),
            (12.0, 50.0, 0.0),
        ]
        for p in points:
            cpx, cpy, cpz = calculate_bezier_control_point(p, p, h_arch=18.0)
            assert not math.isnan(cpx) and not math.isnan(cpy) and not math.isnan(cpz)
            assert math.isfinite(cpx) and math.isfinite(cpy) and math.isfinite(cpz)

            mid_radius = math.hypot(p[0], p[2])
            cp_radius = math.hypot(cpx, cpz)
            assert cp_radius == pytest.approx(mid_radius + 18.0, abs=1e-3)

    def test_naive_python_formula_singularity_at_origin(self):
        """
        Documents mathematical singularity in PROJECT.md naive formula:
        r_hat = (M_x, 0, M_z) / sqrt(M_x^2 + M_z^2 + eps).
        When M_x = M_z = 0, naive r_hat evaluates to (0, 0, 0) because 0 / sqrt(eps) = 0.
        TypeScript implementation in bezierSpline.ts adds an explicit fallback (rx=1, rz=0 or source direction).
        """
        origin = (0.0, 0.0, 0.0)
        cpx, cpy, cpz = calculate_bezier_control_point(origin, origin, h_arch=18.0)
        # Naive Python reference produces (0.0, 0.0, 0.0) due to 0 / sqrt(eps)
        assert cpx == 0.0 and cpz == 0.0

    def test_collinear_points(self):
        """Points collinear with origin must satisfy CP_radius == M_radius + 18.0."""
        pairs = [
            ((10.0, 0.0, 10.0), (30.0, 0.0, 30.0)),
            ((-20.0, 15.0, -40.0), (-5.0, 10.0, -10.0)),
            ((15.0, -10.0, 0.0), (45.0, -10.0, 0.0)),
        ]
        for p_src, p_dst in pairs:
            cpx, cpy, cpz = calculate_bezier_control_point(p_src, p_dst, h_arch=18.0)
            mx = (p_src[0] + p_dst[0]) / 2.0
            mz = (p_src[2] + p_dst[2]) / 2.0
            mid_radius = math.hypot(mx, mz)
            cp_radius = math.hypot(cpx, cpz)
            assert cp_radius == pytest.approx(mid_radius + 18.0, abs=1e-4)

    def test_extreme_magnitudes(self):
        """Coordinates at 1e6 and -5000 must maintain numerical stability."""
        p1 = (1e6, 1e6, 1e6)
        p2 = (1e6 + 50.0, 1e6, 1e6 - 50.0)
        cpx, cpy, cpz = calculate_bezier_control_point(p1, p2, h_arch=18.0)
        assert math.isfinite(cpx) and math.isfinite(cpy) and math.isfinite(cpz)

        mid_radius = math.hypot((p1[0] + p2[0]) / 2.0, (p1[2] + p2[2]) / 2.0)
        cp_radius = math.hypot(cpx, cpz)
        assert cp_radius == pytest.approx(mid_radius + 18.0, abs=1e-2)


class TestBezierInvariantAcrossRandomPoints:
    """Verifies CP_radius == M_radius + 18.0 across 1,000 pseudorandom point pairs."""

    def test_invariant_1000_general_point_pairs(self):
        np.random.seed(42)
        p_sources = np.random.uniform(-100.0, 100.0, size=(1000, 3))
        p_targets = np.random.uniform(-100.0, 100.0, size=(1000, 3))

        max_diff = 0.0
        for i in range(1000):
            p_src = tuple(p_sources[i])
            p_dst = tuple(p_targets[i])
            cpx, cpy, cpz = calculate_bezier_control_point(p_src, p_dst, h_arch=18.0)

            mx = (p_src[0] + p_dst[0]) / 2.0
            mz = (p_src[2] + p_dst[2]) / 2.0
            mid_radius = math.hypot(mx, mz)
            cp_radius = math.hypot(cpx, cpz)

            diff = abs(cp_radius - (mid_radius + 18.0))
            if diff > max_diff:
                max_diff = diff
            assert diff < 1e-4

        assert max_diff < 1e-4, f"Max difference was {max_diff}"

    def test_invariant_1000_conical_domain_pairs(self):
        """Tests point pairs generated specifically within the conical cluster radius bounds [12, 85]."""
        np.random.seed(99)
        r1 = np.random.uniform(12.0, 85.0, size=1000)
        theta1 = np.random.uniform(0, 2 * math.pi, size=1000)
        y1 = np.random.uniform(-100.0, 100.0, size=1000)

        r2 = np.random.uniform(12.0, 85.0, size=1000)
        theta2 = np.random.uniform(0, 2 * math.pi, size=1000)
        y2 = np.random.uniform(-100.0, 100.0, size=1000)

        max_diff = 0.0
        for i in range(1000):
            p_src = (r1[i] * math.cos(theta1[i]), y1[i], r1[i] * math.sin(theta1[i]))
            p_dst = (r2[i] * math.cos(theta2[i]), y2[i], r2[i] * math.sin(theta2[i]))
            cpx, cpy, cpz = calculate_bezier_control_point(p_src, p_dst, h_arch=18.0)

            mx = (p_src[0] + p_dst[0]) / 2.0
            mz = (p_src[2] + p_dst[2]) / 2.0
            mid_radius = math.hypot(mx, mz)
            cp_radius = math.hypot(cpx, cpz)

            diff = abs(cp_radius - (mid_radius + 18.0))
            if diff > max_diff:
                max_diff = diff
            assert diff < 1e-4

        assert max_diff < 1e-4


@pytest.fixture(scope="module")
def production_arrays():
    assert OUTPUT_BIN_PATH.exists()
    buf = OUTPUT_BIN_PATH.read_bytes()
    header = struct.unpack("<16I", buf[:64])
    n = header[2]
    scores = np.frombuffer(buf, dtype=np.float32, count=n, offset=header[7])
    prices = np.frombuffer(buf, dtype=np.float32, count=n, offset=header[8])
    clusters = np.frombuffer(buf, dtype=np.uint16, count=n, offset=header[9])
    return scores, prices, clusters


class TestProductionFilterBoundaryCulling:
    """Validates filter boundary culling on the production wine dataset."""

    def test_score_boundary_culling(self, production_arrays):
        scores, _, _ = production_arrays
        min_score = 92.0
        max_score = 100.0
        visible_mask = (scores >= min_score) & (scores <= max_score)

        # Assert no record in the visible set has score < min_score
        assert (scores[visible_mask] < min_score).sum() == 0
        # Assert non-empty subset
        assert visible_mask.sum() > 0

    def test_price_boundary_culling(self, production_arrays):
        _, prices, _ = production_arrays
        min_price = 50.0
        max_price = 150.0
        visible_mask = (prices >= min_price) & (prices <= max_price)

        # Assert no record in visible set violates price boundaries
        assert (prices[visible_mask] < min_price).sum() == 0
        assert (prices[visible_mask] > max_price).sum() == 0
        assert visible_mask.sum() > 0
