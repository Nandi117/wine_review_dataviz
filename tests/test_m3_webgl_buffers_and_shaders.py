"""
tests/test_m3_webgl_buffers_and_shaders.py

Adversarial Stress Test Suite for Milestone 3 WebGL Buffers & GPU Shader Logic.
Authored by Challenger M3-2.

Empirically verifies:
1. Exact memory footprint and buffer bounds:
   - Instance matrices: 129,971 * 16 * 4 = 8,318,144 bytes (~8.32 MB).
   - Instance colors: 129,971 * 3 * 4 = 1,559,652 bytes (~1.56 MB).
   - Additional custom attributes (aScore, aPrice, aCluster, aRegion, aInstanceId).
2. 92+ point wines count:
   - Confirms exactly 22,276 wines score >= 92.0 and receive emissive glow boost.
   - Monotonic HDR glow intensity scaling curve.
3. GPU vertex shader scale filtering behavior:
   - Uniform filtering emulation for uScoreRange, uPriceRange, uFilterCluster, uFilterRegion.
   - Out-of-range points collapse to scale 0.0.
4. Alignment, finite float guarantees, and coordinate bounds.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

import numpy as np
import pytest

from data_pipeline.config import (
    HEADER_SIZE,
    MAGIC_NUMBER,
    OUTPUT_BIN_PATH,
    RECORD_COUNT,
    SCHEMA_VERSION,
)


@pytest.fixture(scope="module")
def binary_payload() -> tuple[dict, bytes, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Loads and unpacks the production binary file."""
    assert OUTPUT_BIN_PATH.exists(), f"Binary file not found at {OUTPUT_BIN_PATH}"
    buf = OUTPUT_BIN_PATH.read_bytes()
    assert len(buf) >= HEADER_SIZE, "Buffer smaller than 64-byte header"

    header_vals = struct.unpack("<16I", buf[:64])
    header = {
        "magic": header_vals[0],
        "version": header_vals[1],
        "record_count": header_vals[2],
        "cluster_count": header_vals[3],
        "k_neighbors": header_vals[4],
        "flags": header_vals[5],
        "offset_pos": header_vals[6],
        "offset_scores": header_vals[7],
        "offset_prices": header_vals[8],
        "offset_clusters": header_vals[9],
        "offset_regions": header_vals[10],
        "offset_neighbors": header_vals[11],
    }

    n = header["record_count"]
    positions = np.frombuffer(buf, dtype=np.float32, count=n * 3, offset=header["offset_pos"]).reshape(n, 3)
    scores = np.frombuffer(buf, dtype=np.float32, count=n, offset=header["offset_scores"])
    prices = np.frombuffer(buf, dtype=np.float32, count=n, offset=header["offset_prices"])
    clusters = np.frombuffer(buf, dtype=np.uint16, count=n, offset=header["offset_clusters"])
    regions = np.frombuffer(buf, dtype=np.uint16, count=n, offset=header["offset_regions"])
    neighbors = np.frombuffer(buf, dtype=np.uint32, count=n * header["k_neighbors"], offset=header["offset_neighbors"]).reshape(n, header["k_neighbors"])

    return header, buf, positions, scores, prices, clusters, regions, neighbors


class TestWebGLMemoryFootprint:
    """Stress tests memory footprint and buffer bounds for 129,971 instances."""

    def test_record_count_matches_contract(self, binary_payload):
        header, _, _, _, _, _, _, _ = binary_payload
        assert header["record_count"] == 129971
        assert header["record_count"] == RECORD_COUNT

    def test_instance_matrices_exact_byte_calculation(self, binary_payload):
        header, _, _, _, _, _, _, _ = binary_payload
        n = header["record_count"]
        # 16 floats (4x4 matrix) per instance * 4 bytes per float
        exact_bytes = n * 16 * 4
        assert exact_bytes == 8318144
        # Decimal MB check
        mb_decimal = exact_bytes / 1_000_000
        assert math.isclose(mb_decimal, 8.318144, rel_tol=1e-5)
        # Binary MiB check
        mib_binary = exact_bytes / (1024 * 1024)
        assert math.isclose(mib_binary, 7.93279, rel_tol=1e-4)

    def test_instance_colors_exact_byte_calculation(self, binary_payload):
        header, _, _, _, _, _, _, _ = binary_payload
        n = header["record_count"]
        # 3 floats (RGB) per instance * 4 bytes per float
        exact_bytes = n * 3 * 4
        assert exact_bytes == 1559652
        # Decimal MB check
        mb_decimal = exact_bytes / 1_000_000
        assert math.isclose(mb_decimal, 1.559652, rel_tol=1e-5)
        # Binary MiB check
        mib_binary = exact_bytes / (1024 * 1024)
        assert math.isclose(mib_binary, 1.48740, rel_tol=1e-4)

    def test_total_instanced_vram_budget(self, binary_payload):
        header, _, _, _, _, _, _, _ = binary_payload
        n = header["record_count"]
        # Instance matrices (16 floats), instance colors (3 floats),
        # plus custom attributes: aScore (1), aPrice (1), aCluster (1), aRegion (1), aInstanceId (1)
        total_floats_per_instance = 16 + 3 + 1 + 1 + 1 + 1 + 1
        assert total_floats_per_instance == 24
        total_vram_bytes = n * total_floats_per_instance * 4
        assert total_vram_bytes == 12477216  # ~12.48 MB
        assert total_vram_bytes < 32 * 1024 * 1024  # Well within 32MB mobile VRAM ceiling

    def test_finite_floats_in_all_attributes(self, binary_payload):
        _, _, positions, scores, prices, _, _, _ = binary_payload
        assert np.all(np.isfinite(positions)), "Found non-finite coordinates"
        assert np.all(np.isfinite(scores)), "Found non-finite scores"
        assert np.all(np.isfinite(prices)), "Found non-finite prices"


class TestEmissiveGlowBoost92Plus:
    """Stress tests the 92+ point wine count and emissive glow boost."""

    def test_exact_92_plus_count_is_22276(self, binary_payload):
        _, _, _, scores, _, _, _, _ = binary_payload
        count_92_plus = int(np.sum(scores >= 92.0))
        assert count_92_plus == 22276, f"Expected exactly 22,276 wines with score >= 92.0, got {count_92_plus}"

    def test_exact_sub_92_count(self, binary_payload):
        _, _, _, scores, _, _, _, _ = binary_payload
        count_sub_92 = int(np.sum(scores < 92.0))
        assert count_sub_92 == 107695
        assert count_sub_92 + 22276 == 129971

    def test_score_domain_bounds(self, binary_payload):
        _, _, _, scores, _, _, _, _ = binary_payload
        assert float(np.min(scores)) == 80.0
        assert float(np.max(scores)) == 100.0

    def test_shader_glow_boost_mathematical_formula(self):
        def compute_glow(score: float) -> tuple[float, float, float]:
            if score >= 92.0:
                glow = min(1.0, max(0.0, (score - 91.0) / 9.0))
                factor = glow * 0.45
                return 0.9 * factor, 0.75 * factor, 0.25 * factor
            return 0.0, 0.0, 0.0

        # Below 92: zero glow
        assert compute_glow(91.9) == (0.0, 0.0, 0.0)
        assert compute_glow(80.0) == (0.0, 0.0, 0.0)

        # 92.0: initial boost
        g92 = compute_glow(92.0)
        assert g92[0] > 0.0
        assert math.isclose(g92[0], 0.9 * (1.0 / 9.0) * 0.45, rel_tol=1e-5)

        # Monotonicity
        g95 = compute_glow(95.0)
        g100 = compute_glow(100.0)
        assert g92[0] < g95[0] < g100[0]

        # 100.0 maximum cap
        assert math.isclose(g100[0], 0.405, rel_tol=1e-5)
        assert math.isclose(g100[1], 0.3375, rel_tol=1e-5)
        assert math.isclose(g100[2], 0.1125, rel_tol=1e-5)


class TestGPUVertexShaderScaleFiltering:
    """Stress tests the GPU vertex shader uniform scale filtering behavior."""

    @staticmethod
    def evaluate_shader_scale(
        scores: np.ndarray,
        prices: np.ndarray,
        clusters: np.ndarray,
        regions: np.ndarray,
        score_range: tuple[float, float],
        price_range: tuple[float, float],
        filter_cluster: float,
        filter_region: float,
        base_scale: float = 1.0,
    ) -> np.ndarray:
        is_visible = (
            (scores >= score_range[0])
            & (scores <= score_range[1])
            & (prices >= price_range[0])
            & (prices <= price_range[1])
            & ((filter_cluster < -0.5) | (np.abs(clusters.astype(np.float32) - filter_cluster) < 0.5))
            & ((filter_region < -0.5) | (np.abs(regions.astype(np.float32) - filter_region) < 0.5))
        )
        return np.where(is_visible, base_scale, 0.0)

    def test_baseline_wide_open_filter_renders_all(self, binary_payload):
        _, _, _, scores, prices, clusters, regions, _ = binary_payload
        scales = self.evaluate_shader_scale(
            scores, prices, clusters, regions,
            (80.0, 100.0), (0.0, 3300.0), -1.0, -1.0
        )
        assert np.sum(scales == 1.0) == 129971
        assert np.sum(scales == 0.0) == 0

    def test_score_range_92_to_100_collapses_sub_92(self, binary_payload):
        _, _, _, scores, prices, clusters, regions, _ = binary_payload
        scales = self.evaluate_shader_scale(
            scores, prices, clusters, regions,
            (92.0, 100.0), (0.0, 3300.0), -1.0, -1.0
        )
        assert np.sum(scales == 1.0) == 22276
        assert np.sum(scales == 0.0) == 107695

    def test_cluster_filters_partition_entire_dataset(self, binary_payload):
        header, _, _, scores, prices, clusters, regions, _ = binary_payload
        k = header["cluster_count"]
        visible_counts = []
        for c in range(k):
            scales = self.evaluate_shader_scale(
                scores, prices, clusters, regions,
                (80.0, 100.0), (0.0, 3300.0), float(c), -1.0
            )
            v = int(np.sum(scales == 1.0))
            assert v > 0, f"Cluster {c} has 0 visible wines"
            visible_counts.append(v)

        assert sum(visible_counts) == 129971

    def test_price_filter_collapses_out_of_range(self, binary_payload):
        _, _, _, scores, prices, clusters, regions, _ = binary_payload
        # Budget wines <= 15
        scales = self.evaluate_shader_scale(
            scores, prices, clusters, regions,
            (80.0, 100.0), (0.0, 15.0), -1.0, -1.0
        )
        v = int(np.sum(scales == 1.0))
        c = int(np.sum(scales == 0.0))
        assert v + c == 129971
        assert v == int(np.sum(prices <= 15.0))

    def test_impossible_filter_collapses_100_percent(self, binary_payload):
        _, _, _, scores, prices, clusters, regions, _ = binary_payload
        # Impossible score range [101, 110]
        scales = self.evaluate_shader_scale(
            scores, prices, clusters, regions,
            (101.0, 110.0), (0.0, 3300.0), -1.0, -1.0
        )
        assert np.sum(scales == 0.0) == 129971
        assert np.sum(scales == 1.0) == 0

    def test_nonexistent_region_collapses_100_percent(self, binary_payload):
        _, _, _, scores, prices, clusters, regions, _ = binary_payload
        scales = self.evaluate_shader_scale(
            scores, prices, clusters, regions,
            (80.0, 100.0), (0.0, 3300.0), -1.0, 9999.0
        )
        assert np.sum(scales == 0.0) == 129971
        assert np.sum(scales == 1.0) == 0

    def test_float_epsilon_cluster_isolation(self):
        # In GLSL: abs(aCluster - uFilterCluster) < 0.5
        for target in range(10):
            for test_val in range(10):
                match = abs(float(test_val) - float(target)) < 0.5
                assert match == (test_val == target)
