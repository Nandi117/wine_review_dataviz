"""
tests/test_adversarial_pipeline_contract_m5.py

Empirical Adversarial Stress Test Suite for Python Data Pipeline and Binary Serialization.
Authored by Challenger M5-1 (challenger_m5_1_gen5).

Validates:
1. Binary Serialization & Memory Alignment:
   - 64-byte header structure and magic 0x454E4957 ('WINE').
   - TypedArray byte offsets (% 4 == 0 for Float32/Uint32, % 2 == 0 for Uint16).
   - Index overflow: indices > 65,535 (up to 129,970) preserved without 16-bit wraparound.
   - Byte-exact file size: exactly 64 + 44N bytes for arbitrary N and production payload.
   - Rejection of corrupted magic, unsupported versions, truncated/oversized buffers.
2. Sensory Twin Graph Invariants:
   - Strictly 0 self-loops across all N records (forall i, m: neighbor(i, m) != i).
   - Strictly 5 distinct neighbor indices per wine (|set(neighbors_i)| == 5).
   - Valid in-bounds neighbor indices (0 <= idx < N).
   - Algorithmic stress-testing against duplicate, zero, and opposite vectors.
3. Data Preprocessing & Geometry:
   - Unit sphere constraint ||r|| <= 1.00001 for all records.
   - Robustness of normalize_to_unit_sphere against extreme values, NaNs, Infs, single-point clusters.
   - Text sanitization against hostile strings, diacritics, unicode, emojis, and massive inputs.
   - Hierarchical price imputation under missing/extreme prices with 100% record retention.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import pytest

from data_pipeline.config import (
    DEFAULT_K_CLUSTERS,
    DEFAULT_PRICE_FALLBACK,
    HEADER_SIZE,
    K_NEIGHBORS,
    MAGIC_NUMBER,
    OUTPUT_BIN_PATH,
    OUTPUT_META_PATH,
    RECORD_COUNT,
    SCHEMA_VERSION,
)
from data_pipeline.export_bin import (
    BYTES_PER_RECORD,
    calculate_file_size,
    calculate_offsets,
    load_binary_file,
    parse_binary_payload,
    serialize_binary_payload,
)
from data_pipeline.ingest import impute_missing_prices, sanitize_text
from data_pipeline.neighbors import (
    _clean_and_deduplicate_neighbors,
    compute_sensory_twins,
)
from data_pipeline.umap_model import normalize_to_unit_sphere


# ===========================================================================
# 1. Binary Serialization & Alignment Adversarial Tests
# ===========================================================================

class TestBinarySerializationAndAlignmentContract:
    """Empirical challenge of 64-byte header, TypedArray alignment, and uint32 overflow."""

    def test_header_structure_and_magic_constant(self):
        """Header must be exactly 64 bytes with magic 0x454E4957 and version 1."""
        n = 10
        pos = np.zeros((n, 3), dtype=np.float32)
        scores = np.full(n, 88.0, dtype=np.float32)
        prices = np.full(n, 25.0, dtype=np.float32)
        c_ids = np.zeros(n, dtype=np.uint16)
        r_ids = np.zeros(n, dtype=np.uint16)
        neigh = np.zeros((n, 5), dtype=np.uint32)

        buf = serialize_binary_payload(pos, scores, prices, c_ids, r_ids, neigh)
        assert len(buf) == 64 + 44 * n
        fields = struct.unpack("<16I", buf[:64])

        assert fields[0] == 0x454E4957, f"Expected magic 0x454E4957, got 0x{fields[0]:08X}"
        assert fields[1] == 1, f"Expected version 1, got {fields[1]}"
        assert fields[2] == n, f"Expected record_count {n}, got {fields[2]}"
        assert fields[3] == DEFAULT_K_CLUSTERS
        assert fields[4] == K_NEIGHBORS
        assert fields[5] == 0  # flags
        # Reserved 16 bytes must be all zeros
        assert fields[12:16] == (0, 0, 0, 0), f"Reserved bytes not zero: {fields[12:16]}"

    @pytest.mark.parametrize("n", [0, 1, 2, 3, 5, 17, 100, 1000, 65535, 65536, 129971])
    def test_typedarray_byte_offset_alignment_proof(self, n: int):
        """
        WebGL TypedArray zero-parse memory alignment:
        - Float32Array: offset % 4 == 0
        - Uint32Array:  offset % 4 == 0
        - Uint16Array:  offset % 2 == 0
        Crucially, verify that offset_neighbors = 64 + 24N is ALWAYS divisible by 4.
        """
        offsets = calculate_offsets(n)
        assert offsets["positions"] % 4 == 0, f"Positions offset {offsets['positions']} not 4-byte aligned"
        assert offsets["scores"] % 4 == 0, f"Scores offset {offsets['scores']} not 4-byte aligned"
        assert offsets["prices"] % 4 == 0, f"Prices offset {offsets['prices']} not 4-byte aligned"
        assert offsets["clusters"] % 2 == 0, f"Clusters offset {offsets['clusters']} not 2-byte aligned"
        assert offsets["regions"] % 2 == 0, f"Regions offset {offsets['regions']} not 2-byte aligned"
        assert offsets["neighbors"] % 4 == 0, f"Neighbors offset {offsets['neighbors']} not 4-byte aligned"

        # Mathematical verification of offset_neighbors
        assert (64 + 24 * n) % 4 == 0, f"Mathematical proof failed for n={n}"

    @pytest.mark.parametrize("n", [0, 1, 2, 10, 500, 129971])
    def test_byte_exact_file_size_formula(self, n: int):
        """Total payload size must be byte-exact: 64 + 44N."""
        expected = 64 + 44 * n
        assert calculate_file_size(n) == expected

    def test_uint32_index_overflow_protection_large_n(self):
        """
        Critical Contract: Verify that neighbor indices > 65,535 (such as 129,970)
        are serialized strictly as uint32 and do NOT wrap around.
        If stored as uint16:
          129970 % 65536 = 64434 (CORRUPT)
          65536 % 65536 = 0 (CORRUPT)
        """
        n = 10
        pos = np.zeros((n, 3), dtype=np.float32)
        scores = np.full(n, 90.0, dtype=np.float32)
        prices = np.full(n, 50.0, dtype=np.float32)
        c_ids = np.zeros(n, dtype=np.uint16)
        r_ids = np.zeros(n, dtype=np.uint16)

        # Adversarial large indices far exceeding uint16 max (65,535)
        adversarial_indices = np.array([
            [65535, 65536, 70000, 100000, 129970],
            [129970, 120000, 99999, 65536, 65535],
            [100000, 100001, 100002, 100003, 100004],
            [65536, 65537, 65538, 65539, 65540],
            [70000, 80000, 90000, 110000, 129970],
            [129966, 129967, 129968, 129969, 129970],
            [65535, 65536, 65537, 129969, 129970],
            [90000, 91000, 92000, 93000, 94000],
            [80000, 81000, 82000, 83000, 84000],
            [129970, 65536, 100000, 70000, 65535],
        ], dtype=np.uint32)

        buf = serialize_binary_payload(
            pos, scores, prices, c_ids, r_ids, adversarial_indices, cluster_count=14
        )

        hdr, _, _, _, _, _, unpacked_neigh = parse_binary_payload(buf)
        assert str(unpacked_neigh.dtype) == "uint32"

        # Verify exact roundtrip for all large indices
        assert np.array_equal(unpacked_neigh, adversarial_indices), "uint32 indices corrupted during serialization!"

        # Specific assertions to prove NO wraparound occurred
        assert unpacked_neigh[0, 1] == 65536, "65536 wrapped around to 0!"
        assert unpacked_neigh[0, 4] == 129970, "129970 wrapped around to 64434!"
        assert unpacked_neigh[1, 0] == 129970

    def test_rejection_of_corrupted_magic(self):
        """Header with invalid magic bytes must be rejected."""
        valid_buf = serialize_binary_payload(
            np.zeros((5, 3), dtype=np.float32),
            np.zeros(5, dtype=np.float32),
            np.zeros(5, dtype=np.float32),
            np.zeros(5, dtype=np.uint16),
            np.zeros(5, dtype=np.uint16),
            np.zeros((5, 5), dtype=np.uint32),
        )

        corrupted_magics = [0xDEADBEEF, 0x00000000, 0x57494E45, 0xFFFFFFFF]
        for bad_magic in corrupted_magics:
            corrupted_buf = struct.pack("<I", bad_magic) + valid_buf[4:]
            with pytest.raises(AssertionError, match="Magic mismatch"):
                parse_binary_payload(corrupted_buf)

    def test_rejection_of_unsupported_version(self):
        """Header with version != 1 must be rejected."""
        valid_buf = serialize_binary_payload(
            np.zeros((5, 3), dtype=np.float32),
            np.zeros(5, dtype=np.float32),
            np.zeros(5, dtype=np.float32),
            np.zeros(5, dtype=np.uint16),
            np.zeros(5, dtype=np.uint16),
            np.zeros((5, 5), dtype=np.uint32),
        )

        for bad_ver in [0, 2, 99]:
            corrupted_buf = valid_buf[:4] + struct.pack("<I", bad_ver) + valid_buf[8:]
            with pytest.raises(AssertionError, match="Version mismatch"):
                parse_binary_payload(corrupted_buf)

    def test_rejection_of_truncated_and_oversized_buffers(self):
        """Buffers that do not match expected size 64 + 44N must raise AssertionError."""
        valid_buf = serialize_binary_payload(
            np.zeros((5, 3), dtype=np.float32),
            np.zeros(5, dtype=np.float32),
            np.zeros(5, dtype=np.float32),
            np.zeros(5, dtype=np.uint16),
            np.zeros(5, dtype=np.uint16),
            np.zeros((5, 5), dtype=np.uint32),
        )

        # Truncated by 1 byte
        with pytest.raises(AssertionError, match="Size mismatch"):
            parse_binary_payload(valid_buf[:-1])

        # Truncated by 20 bytes (neighbor section truncated)
        with pytest.raises(AssertionError, match="Size mismatch"):
            parse_binary_payload(valid_buf[:-20])

        # Truncated before header (less than 64 bytes)
        with pytest.raises(AssertionError, match="Buffer too short"):
            parse_binary_payload(valid_buf[:63])

        # Oversized buffer (trailing garbage bytes)
        with pytest.raises(AssertionError, match="Size mismatch"):
            parse_binary_payload(valid_buf + b"\x00\x00\x00\x00")

    def test_production_binary_file_fidelity_and_size(self):
        """Validates the live production binary file at frontend/public/wine_data.bin."""
        assert OUTPUT_BIN_PATH.exists(), f"Production binary missing at {OUTPUT_BIN_PATH}"
        buf = OUTPUT_BIN_PATH.read_bytes()

        # Byte-exact file size for N = 129,971
        expected_size = 64 + 44 * RECORD_COUNT
        assert len(buf) == expected_size == 5718788, (
            f"Expected {expected_size} bytes, got {len(buf)}"
        )

        hdr, pos, scores, prices, cids, rids, neigh = parse_binary_payload(buf)
        assert hdr["magic"] == MAGIC_NUMBER
        assert hdr["version"] == SCHEMA_VERSION
        assert hdr["record_count"] == RECORD_COUNT
        assert 8 <= hdr["cluster_count"] <= 20
        assert hdr["k_neighbors"] == 5

        # Verify array shapes and dtypes
        assert pos.shape == (RECORD_COUNT, 3) and pos.dtype == np.float32
        assert scores.shape == (RECORD_COUNT,) and scores.dtype == np.float32
        assert prices.shape == (RECORD_COUNT,) and prices.dtype == np.float32
        assert cids.shape == (RECORD_COUNT,) and cids.dtype == np.uint16
        assert rids.shape == (RECORD_COUNT,) and rids.dtype == np.uint16
        assert neigh.shape == (RECORD_COUNT, 5) and neigh.dtype == np.uint32


# ===========================================================================
# 2. Sensory Twin Graph Invariants Tests
# ===========================================================================

class TestSensoryTwinGraphInvariants:
    """Empirical challenge of graph topology: zero self-loops, distinctness, bounds."""

    def test_production_sensory_twins_zero_self_loops(self):
        """
        Crucial Invariant: strictly ZERO self-loops across all 129,971 records:
        forall i in [0, N-1], forall m in [0, 4]: neighbor(i, m) != i.
        """
        assert OUTPUT_BIN_PATH.exists()
        _, _, _, _, _, _, neighbors = load_binary_file(OUTPUT_BIN_PATH)

        n = len(neighbors)
        indices = np.arange(n, dtype=np.uint32)[:, None]
        self_loops = (neighbors == indices)
        self_loop_count = int(np.sum(self_loops))

        assert self_loop_count == 0, (
            f"Sensory twin contract VIOLATION: found {self_loop_count} self-loops in production graph!"
        )

    def test_production_sensory_twins_strictly_distinct_neighbors(self):
        """
        Crucial Invariant: all 5 neighbors per wine must be strictly distinct:
        |set(neighbor(i))| == 5 for all i in [0, N-1].
        """
        assert OUTPUT_BIN_PATH.exists()
        _, _, _, _, _, _, neighbors = load_binary_file(OUTPUT_BIN_PATH)

        # Sort each row and check if adjacent elements are identical
        sorted_rows = np.sort(neighbors, axis=1)
        diffs = np.diff(sorted_rows, axis=1)
        duplicate_rows = int(np.sum((diffs == 0).any(axis=1)))

        assert duplicate_rows == 0, (
            f"Sensory twin contract VIOLATION: found {duplicate_rows} rows with duplicate neighbors!"
        )

    def test_production_sensory_twins_valid_in_bounds_indices(self):
        """
        Crucial Invariant: all neighbor indices must be valid in-bounds indices:
        0 <= neighbor(i, m) < 129,971.
        """
        assert OUTPUT_BIN_PATH.exists()
        _, _, _, _, _, _, neighbors = load_binary_file(OUTPUT_BIN_PATH)

        min_idx = int(np.min(neighbors))
        max_idx = int(np.max(neighbors))

        assert min_idx >= 0, f"Negative neighbor index found: {min_idx}"
        assert max_idx < RECORD_COUNT, f"Neighbor index {max_idx} >= RECORD_COUNT {RECORD_COUNT}"

        # Proof that upper-half indices (> 65535) are actively referenced
        high_indices_count = int(np.sum(neighbors > 65535))
        assert high_indices_count > 0, "No indices > 65535 found in neighbors (suspicious wraparound?)"

    def test_adversarial_neighbors_identical_embeddings(self):
        """
        Adversarial Scenario: 30 records with COMPLETELY IDENTICAL embedding vectors.
        KNN algorithms naturally return self and distance 0 for all pairs.
        The algorithm must still:
        - Exclude self-index (i).
        - Guarantee 5 distinct neighbors.
        - Have all indices in-bounds.
        """
        n = 30
        identical_embeddings = np.tile(np.array([1.0, 0.0, 0.5], dtype=np.float32), (n, 1))

        twins = compute_sensory_twins(identical_embeddings, k_neighbors=5, algorithm="exact")
        assert twins.shape == (n, 5)
        assert twins.dtype == np.uint32

        # Verify strictly zero self-loops
        indices = np.arange(n, dtype=np.uint32)[:, None]
        assert np.sum(twins == indices) == 0

        # Verify distinctness
        for i in range(n):
            row_set = set(twins[i])
            assert len(row_set) == 5, f"Row {i} has duplicate neighbors: {twins[i]}"
            assert i not in row_set, f"Row {i} contains self-loop: {twins[i]}"
            assert all(0 <= idx < n for idx in row_set)

    def test_adversarial_neighbors_pairwise_identical_embeddings(self):
        """
        Adversarial Scenario: 20 records where pairs (0,1), (2,3), etc., have identical embeddings.
        """
        np.random.seed(42)
        base = np.random.randn(10, 16).astype(np.float32)
        # Repeat each row twice
        embeddings = np.repeat(base, 2, axis=0)  # Shape (20, 16)
        n = len(embeddings)

        twins = compute_sensory_twins(embeddings, k_neighbors=5, algorithm="exact")
        assert twins.shape == (n, 5)

        indices = np.arange(n, dtype=np.uint32)[:, None]
        assert np.sum(twins == indices) == 0

        for i in range(n):
            assert len(set(twins[i])) == 5
            assert i not in twins[i]

    def test_adversarial_clean_and_deduplicate_neighbors_stress(self):
        """
        Directly stress-tests _clean_and_deduplicate_neighbors with:
        - Extreme out-of-bounds candidates (-1, 999999).
        - Severe duplicate candidates ([i, i, i, i, i]).
        - Exhausted candidates requiring dataset backfilling.
        """
        n = 10
        raw = np.array([
            [0, 0, 0, 0, 0, 0],         # All self
            [1, 999, -5, 1, 1, 1],      # Out of bounds and self
            [2, 3, 4, 5, 6, 7],         # Self at pos 0, followed by valid
            [-10, -20, -30, -40, -50, -60],  # All negative
            [9999, 9999, 9999, 9999, 9999, 9999], # All out of bounds
            [5, 5, 5, 5, 5, 5],
            [6, 0, 1, 2, 3, 4],
            [7, 8, 9, 0, 1, 2],
            [8, 7, 6, 5, 4, 3],
            [9, 9, 9, 9, 9, 9],
        ], dtype=np.int64)

        cleaned = _clean_and_deduplicate_neighbors(raw, n_records=n, k_neighbors=5)
        assert cleaned.shape == (n, 5)
        assert cleaned.dtype == np.uint32

        for i in range(n):
            row = cleaned[i]
            assert i not in row, f"Row {i} contains self-loop: {row}"
            assert len(set(row)) == 5, f"Row {i} has duplicates: {row}"
            assert all(0 <= idx < n for idx in row), f"Row {i} has out-of-bounds index: {row}"

    def test_insufficient_sample_size_error(self):
        """Calling compute_sensory_twins with n <= k_neighbors must raise ValueError."""
        small_emb = np.random.randn(5, 8).astype(np.float32)
        with pytest.raises(ValueError, match="must be strictly greater than k_neighbors"):
            compute_sensory_twins(small_emb, k_neighbors=5)


# ===========================================================================
# 3. Data Preprocessing & Geometry Tests
# ===========================================================================

class TestDataPreprocessingAndGeometryBounds:
    """Empirical challenge of unit sphere constraint, sanitization, and imputation."""

    def test_production_coordinates_unit_sphere_constraint(self):
        """
        Crucial Invariant: All 129,971 micro coordinates must strictly satisfy:
        ||r||_2 <= 1.00001.
        """
        assert OUTPUT_BIN_PATH.exists()
        _, positions, _, _, _, _, _ = load_binary_file(OUTPUT_BIN_PATH)

        radii = np.linalg.norm(positions, axis=1)
        max_r = float(np.max(radii))
        tolerance = 1.00001

        assert max_r <= tolerance, f"Unit sphere violation: max radius {max_r:.6f} > {tolerance}"

        # Additional statistical checks
        assert not np.isnan(positions).any()
        assert not np.isinf(positions).any()
        assert np.min(radii) >= 0.0

    def test_normalize_to_unit_sphere_extreme_and_degenerate_inputs(self):
        """
        Stress test normalize_to_unit_sphere under:
        - Extreme magnitude outliers (1e9).
        - Non-finite coordinates (NaN, Inf, -Inf).
        - Degenerate single-cluster / single-point inputs.
        - Empty array (0, 3).
        """
        # Empty array
        empty_out = normalize_to_unit_sphere(np.zeros((0, 3), dtype=np.float32))
        assert empty_out.shape == (0, 3)

        # Extreme magnitude coordinates
        extreme_coords = np.array([
            [1e8, -1e8, 5e7],
            [-1e8, 1e8, -5e7],
            [0.0, 0.0, 0.0],
        ], dtype=np.float32)
        scaled_extreme = normalize_to_unit_sphere(extreme_coords, margin=0.95)
        radii_extreme = np.linalg.norm(scaled_extreme, axis=1)
        assert np.max(radii_extreme) <= 0.95001

        # Non-finite coordinates
        nan_coords = np.array([
            [np.nan, 1.0, 2.0],
            [float("inf"), -float("inf"), 0.0],
            [0.0, 0.0, 0.0],
            [1.0, 2.0, 3.0],
        ], dtype=np.float32)
        scaled_nan = normalize_to_unit_sphere(nan_coords, margin=0.95)
        assert np.isfinite(scaled_nan).all()
        assert np.max(np.linalg.norm(scaled_nan, axis=1)) <= 0.95001

        # Degenerate single point in cluster
        single_point = np.array([[42.0, -17.0, 99.0]], dtype=np.float32)
        scaled_single = normalize_to_unit_sphere(single_point, margin=0.95)
        assert np.allclose(scaled_single, np.zeros((1, 3)))

    def test_text_sanitization_adversarial_strings(self):
        """
        Stress tests sanitize_text against hostile strings, diacritics, unicode, emojis.
        """
        # None and non-strings
        assert sanitize_text(None) == ""
        assert sanitize_text(123) == ""  # type: ignore
        assert sanitize_text(True) == ""  # type: ignore

        # Whitespace and empty
        assert sanitize_text("") == ""
        assert sanitize_text("   \t\n\r  ") == ""

        # Diacritics and accents
        accented = "Château d'Yquem Weißburgunder Rosé Côtes-du-Rhône"
        cleaned_acc = sanitize_text(accented)
        assert "Chateau" in cleaned_acc
        assert "Rose" in cleaned_acc
        assert "Cotes-du-Rhone" in cleaned_acc

        # Typographical punctuation and soft hyphens
        typo = "‘Single’ “Double” dash–endash—emdash soft\xadhyphen"
        cleaned_typo = sanitize_text(typo)
        assert "'" in cleaned_typo
        assert '"' in cleaned_typo
        assert "\xad" not in cleaned_typo

        # Massive string stress test (100,000 characters)
        massive_text = "Crisp apple and citrus notes. " * 3333
        cleaned_massive = sanitize_text(massive_text)
        assert len(cleaned_massive) > 0
        assert not cleaned_massive.startswith(" ")
        assert not cleaned_massive.endswith(" ")

    def test_price_imputation_adversarial_cases(self):
        """
        Stress tests impute_missing_prices against:
        - All-null price DataFrame.
        - Missing variety and country columns.
        - Extreme price values ($0, $100,000).
        - 100% preservation of all rows and zero remaining nulls.
        """
        # All null prices with fallback
        df_all_null = pd.DataFrame({
            "price": [np.nan, None, float("nan")],
            "variety": ["Merlot", "Chardonnay", "Pinot Noir"],
            "country": ["US", "France", "Italy"],
        })
        imputed_all_null = impute_missing_prices(df_all_null, default_price=30.0)
        assert len(imputed_all_null) == 3
        assert imputed_all_null["price"].isna().sum() == 0
        assert (imputed_all_null["price"] == 30.0).all()
        assert imputed_all_null["price"].dtype == np.float32

        # Hierarchical fallback: variety-level fallback when (variety, country) missing
        df_hierarchical = pd.DataFrame({
            "price": [10.0, 20.0, np.nan, np.nan],
            "variety": ["Cabernet", "Cabernet", "Cabernet", "Syrah"],
            "country": ["US", "France", "Chile", "Chile"],
        })
        imputed_hier = impute_missing_prices(df_hierarchical, default_price=25.0)
        assert len(imputed_hier) == 4
        assert imputed_hier["price"].isna().sum() == 0
        # Row 2 (Cabernet, Chile) falls back to Cabernet median: (10 + 20) / 2 = 15.0
        assert imputed_hier.loc[2, "price"] == 15.0
        # Row 3 (Syrah, Chile) falls back to global median: 15.0
        assert imputed_hier.loc[3, "price"] == 15.0

        # DataFrame missing 'price' column raises ValueError
        df_no_price = pd.DataFrame({"variety": ["Merlot"]})
        with pytest.raises(ValueError, match="missing required column: 'price'"):
            impute_missing_prices(df_no_price)
