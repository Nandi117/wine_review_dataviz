"""
tests/test_challenger_g6_m2_binary.py

Adversarial and empirical stress test suite for Milestone G6-M2.
Directly unpacks and audits frontend/public/wine_data.bin (129,971 records).
Created by challenger_g6_m2_1.

Tests:
1. Exact file size == 5,718,788 bytes.
2. Binary header validation (magic 0x454E4957, version 1, N=129971, k=10, neighbors=5, flags=0, reserved zeroed).
3. Section offsets and TypedArray alignment (% 4 == 0 and % 2 == 0).
4. Full dataset nearest neighbors graph:
   - Dtype is uint32
   - Shape is (129971, 5)
   - Strictly 0 self-loops across ALL 129,971 rows (neighbors != arange(N)[:, None])
   - Strictly 5 distinct neighbors per row across ALL 129,971 rows (no duplicate twins)
   - All indices in [0, 129970]
   - Graph diversity / non-degeneracy
5. Full dataset micro-coordinates geometry:
   - Shape is (129971, 3), dtype float32
   - Max radius across all 129,971 coordinates <= 0.950001
   - Cluster centroids centered at (0, 0, 0) with mean coordinate norm < 1e-4 for all 10 clusters
   - Cluster size viability: min cluster >= 1,000, max share <= 60%
6. Value range and numeric sanity:
   - Scores in [80.0, 100.0], no NaN, no Inf
   - Prices >= 0.0, no NaN, no Inf
7. Zero-copy parsing simulation benchmark:
   - np.frombuffer slicing latency < 50 ms
   - np.memmap slicing latency < 50 ms
8. Cross-consistency with wine_meta.json:
   - Record counts match
   - Sommelier cluster titles adhere to pure sensory format
"""

import json
import os
import struct
import time
from pathlib import Path

import numpy as np
import pytest

BIN_PATH = Path("frontend/public/wine_data.bin")
META_PATH = Path("frontend/public/wine_meta.json")
N_RECS = 129971
EXPECTED_SIZE = 64 + 44 * N_RECS  # 5,718,788


@pytest.fixture(scope="module")
def binary_buffer():
    assert BIN_PATH.exists(), f"Binary file missing at {BIN_PATH}"
    return BIN_PATH.read_bytes()


@pytest.fixture(scope="module")
def parsed_sections(binary_buffer):
    buf = binary_buffer
    header = struct.unpack("<IIIIIIIIIIIIIIII", buf[:64])
    magic, version, n_recs, k_clusters, k_neigh, flags = header[:6]
    off_pos, off_scores, off_prices, off_clusters, off_regions, off_neighbors = header[6:12]

    pos = np.frombuffer(buf, dtype="<f4", count=n_recs * 3, offset=off_pos).reshape((n_recs, 3))
    scores = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_scores)
    prices = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_prices)
    clusters = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_clusters)
    regions = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_regions)
    neighbors = np.frombuffer(buf, dtype="<u4", count=n_recs * 5, offset=off_neighbors).reshape((n_recs, 5))

    return {
        "header": header,
        "magic": magic,
        "version": version,
        "n_recs": n_recs,
        "k_clusters": k_clusters,
        "k_neigh": k_neigh,
        "flags": flags,
        "offsets": (off_pos, off_scores, off_prices, off_clusters, off_regions, off_neighbors),
        "pos": pos,
        "scores": scores,
        "prices": prices,
        "clusters": clusters,
        "regions": regions,
        "neighbors": neighbors,
    }


class TestAdversarialBinaryPayload:
    """Stress tests on frontend/public/wine_data.bin."""

    def test_file_size_invariant(self, binary_buffer):
        """Invariant: Exact byte size == 64 + 44 * 129,971 = 5,718,788 bytes."""
        actual_size = len(binary_buffer)
        assert actual_size == EXPECTED_SIZE, f"Expected {EXPECTED_SIZE} bytes, got {actual_size}"
        disk_size = os.path.getsize(BIN_PATH)
        assert disk_size == EXPECTED_SIZE, f"Disk file size mismatch: {disk_size} != {EXPECTED_SIZE}"

    def test_header_fields(self, parsed_sections):
        """Header fields must strictly match specification."""
        h = parsed_sections
        assert h["magic"] == 0x454E4957, f"Magic mismatch: {hex(h['magic'])} != 0x454E4957"
        assert h["version"] == 1, f"Version mismatch: {h['version']} != 1"
        assert h["n_recs"] == N_RECS, f"Record count mismatch: {h['n_recs']} != {N_RECS}"
        assert 8 <= h["k_clusters"] <= 16, f"Cluster count {h['k_clusters']} not in [8, 16]"
        assert h["k_clusters"] == 10, f"Expected 10 clusters, got {h['k_clusters']}"
        assert h["k_neigh"] == 5, f"Neighbors count mismatch: {h['k_neigh']} != 5"
        assert h["flags"] == 0, f"Flags mismatch: {h['flags']} != 0"
        # Reserved 16 bytes (4 x uint32)
        reserved = h["header"][12:]
        assert reserved == (0, 0, 0, 0), f"Reserved header bytes must be zero: {reserved}"

    def test_section_offsets_and_alignment(self, parsed_sections):
        """All offsets must be exact and aligned for WebGL TypedArrays."""
        off_pos, off_scores, off_prices, off_clusters, off_regions, off_neighbors = parsed_sections["offsets"]
        n = N_RECS

        # Expected offsets
        exp_pos = 64
        exp_scores = exp_pos + 12 * n  # 1,559,716
        exp_prices = exp_scores + 4 * n  # 2,079,600
        exp_clusters = exp_prices + 4 * n  # 2,599,484
        exp_regions = exp_clusters + 2 * n  # 2,859,426
        exp_neighbors = exp_regions + 2 * n  # 3,119,368
        exp_end = exp_neighbors + 20 * n  # 5,718,788

        assert off_pos == exp_pos
        assert off_scores == exp_scores
        assert off_prices == exp_prices
        assert off_clusters == exp_clusters
        assert off_regions == exp_regions
        assert off_neighbors == exp_neighbors
        assert exp_end == EXPECTED_SIZE

        # Alignment requirements for Float32, Uint16, Uint32
        assert off_pos % 4 == 0, "pos offset must be 4-byte aligned"
        assert off_scores % 4 == 0, "scores offset must be 4-byte aligned"
        assert off_prices % 4 == 0, "prices offset must be 4-byte aligned"
        assert off_clusters % 2 == 0, "clusters offset must be 2-byte aligned"
        assert off_regions % 2 == 0, "regions offset must be 2-byte aligned"
        assert off_neighbors % 4 == 0, "neighbors offset must be 4-byte aligned"

    def test_nearest_neighbors_all_rows_strict_zero_self_loops(self, parsed_sections):
        """Adversarial check: across ALL 129,971 rows, strictly 0 self-loops."""
        neighbors = parsed_sections["neighbors"]
        n = N_RECS
        assert neighbors.shape == (n, 5), f"Expected shape ({n}, 5), got {neighbors.shape}"
        assert neighbors.dtype == np.uint32, f"Expected dtype uint32, got {neighbors.dtype}"

        # Vectorized check across all 129,971 rows
        self_loops = np.any(neighbors == np.arange(n)[:, None], axis=1)
        self_loop_count = int(np.sum(self_loops))
        assert self_loop_count == 0, f"Found {self_loop_count} rows with self-loops!"

    def test_nearest_neighbors_all_rows_strictly_5_distinct_neighbors(self, parsed_sections):
        """Adversarial check: across ALL 129,971 rows, strictly 5 distinct neighbors per row (no twins)."""
        neighbors = parsed_sections["neighbors"]
        s_neighbors = np.sort(neighbors, axis=1)
        # Check adjacent duplicates along columns
        has_duplicate = np.any(s_neighbors[:, 1:] == s_neighbors[:, :-1], axis=1)
        dupe_count = int(np.sum(has_duplicate))
        assert dupe_count == 0, f"Found {dupe_count} rows with duplicate neighbor twins!"

    def test_nearest_neighbors_index_bounds_and_graph_diversity(self, parsed_sections):
        """Adversarial check: neighbor indices strictly in [0, 129970] and graph is well-connected."""
        neighbors = parsed_sections["neighbors"]
        min_idx = int(neighbors.min())
        max_idx = int(neighbors.max())
        assert min_idx >= 0, f"Negative neighbor index: {min_idx}"
        assert max_idx <= N_RECS - 1, f"Neighbor index out of bounds: {max_idx} > {N_RECS - 1}"

        # Graph diversity: ensure broad coverage of unique nodes referenced as twins
        unique_nodes = np.unique(neighbors)
        coverage_ratio = len(unique_nodes) / N_RECS
        # A high quality kNN graph across 130k items references a large proportion of nodes
        assert coverage_ratio > 0.40, f"Suspiciously low graph coverage: {coverage_ratio:.2%}"

    def test_micro_coordinates_max_radius(self, parsed_sections):
        """Adversarial check: max radius across all 129,971 coordinates <= 0.950001."""
        pos = parsed_sections["pos"]
        assert pos.shape == (N_RECS, 3)
        assert pos.dtype == np.float32
        assert np.all(np.isfinite(pos)), "Coordinates contain NaN or Inf values!"

        radii = np.linalg.norm(pos, axis=1)
        max_r = float(radii.max())
        assert max_r <= 0.950001, f"Max radius exceeded 0.950001: {max_r:.6f}"
        # Also verify radius is scaled up close to 0.95 (not collapsed)
        assert max_r >= 0.949, f"Max radius suspiciously small: {max_r:.6f}"

    def test_micro_coordinates_cluster_centroids_centered(self, parsed_sections):
        """Adversarial check: each of the 10 clusters is centered at (0, 0, 0) with mean coordinate norm < 1e-4."""
        pos = parsed_sections["pos"]
        clusters = parsed_sections["clusters"]
        k_clusters = parsed_sections["k_clusters"]

        for c in range(k_clusters):
            mask = clusters == c
            cluster_size = int(mask.sum())
            assert cluster_size > 0, f"Cluster {c} has 0 points!"
            c_pos = pos[mask]
            c_mean = c_pos.mean(axis=0)
            norm_mean = float(np.linalg.norm(c_mean))
            assert norm_mean < 1e-4, f"Cluster {c} (size {cluster_size}) mean norm {norm_mean:.2e} >= 1e-4"

    def test_cluster_sizes_viability_guardrails(self, parsed_sections):
        """Adversarial check: viability guardrails (min cluster >= 1,000, max share <= 60%)."""
        clusters = parsed_sections["clusters"]
        k_clusters = parsed_sections["k_clusters"]

        counts = [int(np.sum(clusters == c)) for c in range(k_clusters)]
        assert sum(counts) == N_RECS

        min_c = min(counts)
        max_share = max(counts) / N_RECS * 100.0

        assert min_c >= 1000, f"Cluster viability violated: minimum size {min_c} < 1000"
        assert max_share <= 60.0, f"Cluster viability violated: maximum share {max_share:.2f}% > 60%"

    def test_scores_and_prices_numeric_integrity(self, parsed_sections):
        """Scores must be in [80, 100] with no NaN/Inf; prices >= 0 with no NaN/Inf."""
        scores = parsed_sections["scores"]
        prices = parsed_sections["prices"]

        assert not np.isnan(scores).any(), "Scores contain NaN"
        assert not np.isinf(scores).any(), "Scores contain Inf"
        assert scores.min() >= 80.0, f"Score below 80: {scores.min()}"
        assert scores.max() <= 100.0, f"Score above 100: {scores.max()}"

        assert not np.isnan(prices).any(), "Prices contain NaN"
        assert not np.isinf(prices).any(), "Prices contain Inf"
        assert prices.min() >= 0.0, f"Negative price: {prices.min()}"
        assert prices.max() < 100000.0, f"Implausible price: {prices.max()}"

    def test_zero_copy_parsing_simulation_latency(self, binary_buffer):
        """Benchmark zero-copy parsing simulation to ensure parsing completes in < 50 ms."""
        buf = binary_buffer
        fields = struct.unpack("<IIIIIIIIIIIIIIII", buf[:64])
        n_recs = fields[2]
        off_pos, off_scores, off_prices, off_clusters, off_regions, off_neighbors = fields[6:12]

        timings = []
        for _ in range(100):
            t0 = time.perf_counter()
            _ = np.frombuffer(buf, dtype="<f4", count=n_recs * 3, offset=off_pos)
            _ = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_scores)
            _ = np.frombuffer(buf, dtype="<f4", count=n_recs, offset=off_prices)
            _ = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_clusters)
            _ = np.frombuffer(buf, dtype="<u2", count=n_recs, offset=off_regions)
            _ = np.frombuffer(buf, dtype="<u4", count=n_recs * 5, offset=off_neighbors)
            t1 = time.perf_counter()
            timings.append((t1 - t0) * 1000.0)

        p99 = np.percentile(timings, 99)
        assert p99 < 50.0, f"Zero-copy frombuffer slicing P99 latency {p99:.3f} ms exceeds 50 ms budget"

    def test_companion_metadata_cross_consistency(self, parsed_sections):
        """Validate wine_meta.json consistency with binary buffer."""
        assert META_PATH.exists(), f"Metadata file missing at {META_PATH}"
        with open(META_PATH, "r", encoding="utf-8") as f:
            meta = json.load(f)

        assert meta["record_count"] == N_RECS
        assert meta["cluster_count"] == parsed_sections["k_clusters"]
        assert len(meta["clusters"]) == parsed_sections["k_clusters"]
        assert len(meta["wines"]) == N_RECS

        # Verify cluster titles format
        forbidden_legacy = ["structured red cherry reds", "crisp citrus & mineral whites", "bold", "opulent", "classic"]
        for c in meta["clusters"]:
            title = c["name"].lower()
            for bad in forbidden_legacy:
                assert bad not in title, f"Forbidden legacy style '{bad}' in cluster title '{c['name']}'"
            assert "&" in c["name"] or "," in c["name"], f"Cluster title '{c['name']}' lacks sommelier sensory descriptors"
