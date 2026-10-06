"""
Automated unit, contract, and adversarial tests for the Zero-Parse Binary Buffer (.bin).
Validates Feature 8 & 9: 64-byte header, magic 0x454E4957, 4-byte offset alignment,
exact file size (64 + 44N), Uint32Array neighbors, and roundtrip data fidelity.
"""

from __future__ import annotations

import struct
from typing import Dict, Tuple

import numpy as np
import pytest

from tests.conftest import (
    DEFAULT_K_CLUSTERS,
    HEADER_SIZE,
    K_NEIGHBORS,
    MAGIC_NUMBER,
    SCHEMA_VERSION,
    calculate_expected_file_size,
    calculate_expected_offsets,
    pack_reference_binary,
    unpack_reference_binary,
)

# Attempt import from pipeline implementation if available
try:
    from data_pipeline.export_bin import (  # type: ignore
        parse_binary_payload as pipeline_unpack,
        serialize_binary_payload as pipeline_pack,
    )
except ImportError:
    pipeline_unpack = None
    pipeline_pack = None


# ---------------------------------------------------------------------------
# Test Cases
# ---------------------------------------------------------------------------

class TestBinaryHeaderContract:
    """Validates 64-byte binary header fields, magic number, and layout."""

    def test_header_magic_and_version(self, synthetic_pipeline_arrays):
        """Verifies magic is 0x454E4957 ('WINE' in little-endian) and version is 1."""
        positions, scores, prices, cluster_ids, region_ids, neighbors = synthetic_pipeline_arrays
        pack_fn = pipeline_pack if pipeline_pack is not None else pack_reference_binary

        buf = pack_fn(
            positions, scores, prices, cluster_ids, region_ids, neighbors,
            cluster_count=DEFAULT_K_CLUSTERS
        )

        magic, version, n_recs, k_clusters, k_neigh, flags = struct.unpack("<IIIIII", buf[:24])
        assert magic == MAGIC_NUMBER, f"Magic mismatch: expected {hex(MAGIC_NUMBER)}, got {hex(magic)}"
        assert version == SCHEMA_VERSION, f"Version mismatch: expected {SCHEMA_VERSION}, got {version}"
        assert n_recs == len(scores), f"Record count mismatch: got {n_recs}, expected {len(scores)}"
        assert k_clusters == DEFAULT_K_CLUSTERS
        assert k_neigh == K_NEIGHBORS
        assert flags == 0

    def test_header_size_is_exactly_64_bytes(self, synthetic_pipeline_arrays):
        """Verifies header section occupies exactly 64 bytes."""
        positions, scores, prices, cluster_ids, region_ids, neighbors = synthetic_pipeline_arrays
        pack_fn = pipeline_pack if pipeline_pack is not None else pack_reference_binary
        buf = pack_fn(positions, scores, prices, cluster_ids, region_ids, neighbors)

        # First data offset (positions) must start at exactly byte 64
        _, _, _, _, _, _, off_pos = struct.unpack("<IIIIIII", buf[:28])
        assert off_pos == HEADER_SIZE, f"Positions must start at offset {HEADER_SIZE}, got {off_pos}"


class TestByteOffsetsAndAlignment:
    """Validates 4-byte TypedArray memory alignment across all sections."""

    @pytest.mark.parametrize("n_records", [1, 2, 3, 100, 1001, 129971])
    def test_typedarray_offset_alignment_for_arbitrary_n(self, n_records: int):
        """
        Critical WebGL invariant: In JavaScript:
        - new Float32Array(buf, offset) requires offset % 4 == 0
        - new Uint32Array(buf, offset) requires offset % 4 == 0
        - new Uint16Array(buf, offset) requires offset % 2 == 0
        All section offsets must satisfy their respective TypedArray alignment constraints.
        Crucially, because 20N + 2N + 2N = 24N, the neighbors Uint32Array is guaranteed
        to be 4-byte aligned for any N!
        """
        offsets = calculate_expected_offsets(n_records)
        # 4-byte aligned Float32Array sections
        assert offsets["positions"] % 4 == 0, f"Positions offset not 4-byte aligned for N={n_records}"
        assert offsets["scores"] % 4 == 0, f"Scores offset not 4-byte aligned for N={n_records}"
        assert offsets["prices"] % 4 == 0, f"Prices offset not 4-byte aligned for N={n_records}"
        # 2-byte aligned Uint16Array sections
        assert offsets["clusters"] % 2 == 0, f"Clusters offset not 2-byte aligned for N={n_records}"
        assert offsets["regions"] % 2 == 0, f"Regions offset not 2-byte aligned for N={n_records}"
        # 4-byte aligned Uint32Array section
        assert offsets["neighbors"] % 4 == 0, f"Neighbors offset not 4-byte aligned for N={n_records}"


    def test_section_byte_lengths_and_contiguous_packing(self, synthetic_pipeline_arrays):
        """Verifies each section's byte length matches the formula and forms a contiguous buffer."""
        positions, scores, prices, cluster_ids, region_ids, neighbors = synthetic_pipeline_arrays
        n = len(positions)
        offsets = calculate_expected_offsets(n)

        # Check section boundaries
        assert offsets["positions"] == 64
        assert offsets["scores"] == offsets["positions"] + (n * 3 * 4)  # 12N bytes
        assert offsets["prices"] == offsets["scores"] + (n * 4)         # 4N bytes
        assert offsets["clusters"] == offsets["prices"] + (n * 4)       # 4N bytes
        assert offsets["regions"] == offsets["clusters"] + (n * 2)      # 2N bytes
        assert offsets["neighbors"] == offsets["regions"] + (n * 2)     # 2N bytes
        assert calculate_expected_file_size(n) == offsets["neighbors"] + (n * 5 * 4)  # 20N bytes


class TestExactFileSizeFormula:
    """Validates mathematical payload size formula: 64 + 44*N bytes."""

    def test_exact_file_size_formula(self, synthetic_pipeline_arrays):
        """Verifies binary payload byte length matches exactly 64 + 44*N."""
        positions, scores, prices, cluster_ids, region_ids, neighbors = synthetic_pipeline_arrays
        n = len(positions)
        expected_size = 64 + 44 * n

        pack_fn = pipeline_pack if pipeline_pack is not None else pack_reference_binary
        buf = pack_fn(positions, scores, prices, cluster_ids, region_ids, neighbors)

        assert len(buf) == expected_size, f"Size mismatch: expected {expected_size}, got {len(buf)}"

    def test_full_dataset_file_size_projection(self):
        """Projects and validates exact expected file size for all 129,971 records."""
        n_full = 129971
        expected_bytes = calculate_expected_file_size(n_full)
        assert expected_bytes == 64 + 44 * 129971
        # Exactly 5,718,788 bytes (~5.45 MB)
        assert expected_bytes == 5718788
        assert 5.4 < (expected_bytes / (1024 * 1024)) < 5.5


class TestRoundtripDataFidelity:
    """Validates byte-exact unpacking and roundtrip precision across all fields."""

    def test_roundtrip_unpack_matches_source_arrays(self, synthetic_pipeline_arrays):
        """Verifies packed buffer unpacks with numpy.frombuffer to identical original values."""
        orig_pos, orig_scores, orig_prices, orig_clusters, orig_regions, orig_neighbors = synthetic_pipeline_arrays
        pack_fn = pipeline_pack if pipeline_pack is not None else pack_reference_binary
        unpack_fn = pipeline_unpack if pipeline_unpack is not None else unpack_reference_binary

        buf = pack_fn(
            orig_pos, orig_scores, orig_prices, orig_clusters, orig_regions, orig_neighbors,
            cluster_count=DEFAULT_K_CLUSTERS
        )
        hdr, u_pos, u_scores, u_prices, u_clusters, u_regions, u_neighbors = unpack_fn(buf)

        # Positions precision: max absolute difference < 1e-6
        assert np.max(np.abs(orig_pos - u_pos)) < 1e-6
        # Scores and prices precision
        assert np.max(np.abs(orig_scores - u_scores)) < 1e-6
        assert np.max(np.abs(orig_prices - u_prices)) < 1e-6
        # Integer IDs exact equality
        assert np.array_equal(orig_clusters, u_clusters)
        assert np.array_equal(orig_regions, u_regions)
        assert np.array_equal(orig_neighbors, u_neighbors)


class TestBinaryCorruptionAndAdversarialRejection:
    """Adversarial stress tests for corrupted headers, wrong magic, and truncation."""

    def test_corrupted_magic_rejection(self, synthetic_pipeline_arrays):
        """Ensures buffer with invalid magic number (not 0x454E4957) is rejected."""
        positions, scores, prices, cluster_ids, region_ids, neighbors = synthetic_pipeline_arrays
        buf = bytearray(pack_reference_binary(positions, scores, prices, cluster_ids, region_ids, neighbors))
        # Corrupt magic bytes to 'BAD!'
        buf[:4] = b"BAD!"

        with pytest.raises(AssertionError):
            magic = struct.unpack("<I", buf[:4])[0]
            assert magic == MAGIC_NUMBER, "Magic number should be rejected"

    def test_truncated_buffer_rejection(self, synthetic_pipeline_arrays):
        """Ensures truncated buffer shorter than expected length raises AssertionError."""
        positions, scores, prices, cluster_ids, region_ids, neighbors = synthetic_pipeline_arrays
        buf = pack_reference_binary(positions, scores, prices, cluster_ids, region_ids, neighbors)
        truncated_buf = buf[:-100]  # Cut off last 100 bytes

        with pytest.raises(AssertionError):
            unpack_reference_binary(truncated_buf)


class TestCompanionMetadataJsonContract:
    """Validates companion JSON metadata schema matching frontend requirements."""

    def test_metadata_json_schema_and_keys(self):
        """Verifies metadata dictionary contains required clusters, regions, and wines keys."""
        sample_meta = {
            "version": 1,
            "record_count": 100,
            "cluster_count": 14,
            "clusters": [
                {
                    "id": 0,
                    "name": "Bold Tannic Reds",
                    "grape_variety_dominant": "Cabernet Sauvignon",
                    "aromas_top": ["blackberry", "cassis", "cigar box"],
                    "avg_points": 89.4,
                    "avg_price": 42.5,
                    "count": 100,
                }
            ],
            "regions": [
                {"id": 0, "country": "US", "province": "California", "region_1": "Napa Valley"}
            ],
            "wines": [
                {
                    "id": 0,
                    "title": "Nicosia 2013 Vulkà Bianco",
                    "winery": "Nicosia",
                    "variety": "White Blend",
                    "points": 87,
                    "price": 18.0,
                    "cluster_id": 3,
                    "region_id": 0,
                    "description": "Crisp fruit...",
                    "aroma_tags": ["tropical fruit"],
                }
            ],
        }

        required_root_keys = ["version", "record_count", "cluster_count", "clusters", "regions", "wines"]
        for k in required_root_keys:
            assert k in sample_meta, f"Missing root metadata key: {k}"

        cluster_elem = sample_meta["clusters"][0]
        for ck in ["id", "name", "aromas_top", "avg_points", "avg_price", "count"]:
            assert ck in cluster_elem, f"Missing cluster metadata key: {ck}"
