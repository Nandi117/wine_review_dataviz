"""
tests/test_challenger_m2_resilience.py

Adversarial Stress Test Suite for Milestone 2 by Challenger M2-2.
Empirically stress-tests:
1. Round-trip deserialization fidelity & float equality with metadata.
2. Boundary conditions: corrupted magic numbers, unsupported versions, truncated files,
   oversized payloads, misaligned offsets, and array shape mismatches.
3. Wine index boundaries (> 65535 up to 129,970) verifying zero 16-bit truncation/wraparound.
4. Companion metadata JSON integrity: cluster top aroma terms, title/winery character sanity.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Dict

import numpy as np
import pytest

from data_pipeline.config import (
    HEADER_SIZE,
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
    load_companion_metadata_json,
    parse_binary_payload,
    serialize_binary_payload,
)


# ---------------------------------------------------------------------------
# Test Suite 1: Round-Trip Deserialization Fidelity & Float Equality
# ---------------------------------------------------------------------------

class TestRoundtripDeserializationFidelity:
    """Verifies unpack fidelity and float equality between binary records and metadata."""

    def test_production_binary_file_exists_and_matches_size(self):
        """Verifies production binary file exists and matches exact 64 + 44N formula."""
        bin_path = Path(OUTPUT_BIN_PATH)
        assert bin_path.exists(), f"Production binary file missing at {bin_path}"

        expected_size = 64 + BYTES_PER_RECORD * RECORD_COUNT
        actual_size = bin_path.stat().st_size
        assert actual_size == expected_size, (
            f"File size mismatch: expected {expected_size} bytes, got {actual_size}"
        )

    def test_production_binary_and_metadata_float_equality(self):
        """
        Cross-validates production wine_data.bin against wine_meta.json:
        - Scores in binary (float32) equal points in metadata (int) with zero error.
        - Prices in binary (float32) equal prices in metadata (round 2) with zero error.
        - Cluster IDs in binary match metadata cluster_ids exactly.
        - Region IDs in binary match metadata region_ids exactly.
        """
        bin_path = Path(OUTPUT_BIN_PATH)
        meta_path = Path(OUTPUT_META_PATH)

        assert bin_path.exists(), f"Binary file missing at {bin_path}"
        assert meta_path.exists(), f"Metadata file missing at {meta_path}"

        hdr, pos, scores, prices, clusters, regions, twins = load_binary_file(bin_path)
        meta = load_companion_metadata_json(meta_path)
        wines = meta["wines"]

        assert hdr["record_count"] == len(wines) == RECORD_COUNT
        assert hdr["cluster_count"] == meta["cluster_count"]

        meta_points = np.array([w["points"] for w in wines], dtype=np.float32)
        meta_prices = np.array([w["price"] for w in wines], dtype=np.float32)
        meta_clusters = np.array([w["cluster_id"] for w in wines], dtype=np.uint16)
        meta_regions = np.array([w["region_id"] for w in wines], dtype=np.uint16)

        # Assert score float equality
        score_diff = np.max(np.abs(scores - meta_points))
        assert score_diff == 0.0, f"Max score discrepancy: {score_diff}"

        # Assert price float equality (binary float32 vs metadata price)
        price_diff = np.max(np.abs(np.round(prices, 2) - np.round(meta_prices, 2)))
        assert price_diff == 0.0, f"Max price discrepancy: {price_diff}"

        # Assert integer assignments exact equality
        assert np.array_equal(clusters, meta_clusters), "Cluster IDs do not match metadata"
        assert np.array_equal(regions, meta_regions), "Region IDs do not match metadata"

    def test_ieee754_bit_exact_roundtrip_all_arrays(self):
        """Unpacks production wine_data.bin, re-serializes, and verifies bit-exact binary equality."""
        bin_path = Path(OUTPUT_BIN_PATH)
        orig_bytes = bin_path.read_bytes()

        hdr, pos, scores, prices, clusters, regions, twins = parse_binary_payload(orig_bytes)

        repacked_bytes = serialize_binary_payload(
            positions=pos,
            scores=scores,
            prices=prices,
            cluster_ids=clusters,
            region_ids=regions,
            neighbor_indices=twins,
            cluster_count=hdr["cluster_count"],
            version=hdr["version"],
            magic=hdr["magic"],
            flags=hdr["flags"],
        )

        assert len(repacked_bytes) == len(orig_bytes)
        assert repacked_bytes == orig_bytes, "Re-serialized buffer is not bit-exact to original file"

    def test_synthetic_arbitrary_floats_fidelity(self):
        """Stress-tests float precision roundtrip with extreme values (subnormal, large, fractional)."""
        n = 50
        extreme_floats = np.array([
            0.0, -0.0, 1.0, -1.0, 1e-6, 1e6, 3.1415927, -2.7182817, 88.8888, 0.0001234
        ], dtype=np.float32)
        pos = np.tile(extreme_floats[:3], (n, 1)).astype(np.float32)
        scores = np.tile(extreme_floats[3], n).astype(np.float32)
        prices = np.tile(extreme_floats[4], n).astype(np.float32)
        clusters = np.zeros(n, dtype=np.uint16)
        regions = np.zeros(n, dtype=np.uint16)
        neighbors = np.zeros((n, 5), dtype=np.uint32)

        payload = serialize_binary_payload(pos, scores, prices, clusters, regions, neighbors)
        _, u_pos, u_scores, u_prices, _, _, _ = parse_binary_payload(payload)

        assert np.array_equal(pos, u_pos)
        assert np.array_equal(scores, u_scores)
        assert np.array_equal(prices, u_prices)


# ---------------------------------------------------------------------------
# Test Suite 2: Boundary Conditions and Corruption Resilience
# ---------------------------------------------------------------------------

class TestBoundaryConditionsAndCorruptionResilience:
    """Stress-tests invalid headers, corruption, truncation, and misaligned offsets."""

    @pytest.fixture
    def valid_payload(self) -> bytes:
        """Generates a small valid binary payload for corruption testing."""
        n = 20
        pos = np.random.uniform(-1, 1, (n, 3)).astype(np.float32)
        scores = np.random.uniform(80, 100, n).astype(np.float32)
        prices = np.random.uniform(5, 500, n).astype(np.float32)
        clusters = np.random.randint(0, 10, n, dtype=np.uint16)
        regions = np.random.randint(0, 50, n, dtype=np.uint16)
        neighbors = np.random.randint(0, n, (n, 5), dtype=np.uint32)
        return serialize_binary_payload(pos, scores, prices, clusters, regions, neighbors)

    @pytest.mark.parametrize("corrupt_magic", [
        0x00000000,
        0xFFFFFFFF,
        0x57494E45,  # 'ENIW' (swapped endianness)
        0x41414141,  # 'AAAA'
    ])
    def test_corrupted_magic_numbers_rejection(self, valid_payload: bytes, corrupt_magic: int):
        """Verifies that any magic number differing from 0x454E4957 raises AssertionError."""
        tampered = bytearray(valid_payload)
        tampered[:4] = struct.pack("<I", corrupt_magic)
        with pytest.raises(AssertionError, match="Magic mismatch"):
            parse_binary_payload(bytes(tampered))

    @pytest.mark.parametrize("bad_version", [0, 2, 99, 0xFFFFFFFF])
    def test_unsupported_schema_version_rejection(self, valid_payload: bytes, bad_version: int):
        """Verifies that schema version != 1 raises AssertionError."""
        tampered = bytearray(valid_payload)
        tampered[4:8] = struct.pack("<I", bad_version)
        with pytest.raises(AssertionError, match="Version mismatch"):
            parse_binary_payload(bytes(tampered))

    @pytest.mark.parametrize("trunc_len", [0, 1, 16, 32, 63])
    def test_sub_header_truncation_rejection(self, valid_payload: bytes, trunc_len: int):
        """Verifies that buffers shorter than 64-byte header raise AssertionError."""
        with pytest.raises(AssertionError, match="Buffer too short"):
            parse_binary_payload(valid_payload[:trunc_len])

    @pytest.mark.parametrize("cutoff", [1, 2, 4, 20, 100, 300])
    def test_arbitrary_payload_truncation_rejection(self, valid_payload: bytes, cutoff: int):
        """Verifies that truncated payloads shorter than expected file size raise AssertionError."""
        truncated = valid_payload[:-cutoff]
        with pytest.raises(AssertionError, match="Size mismatch"):
            parse_binary_payload(truncated)

    @pytest.mark.parametrize("extra_bytes", [1, 4, 16, 64])
    def test_trailing_overflow_payload_rejection(self, valid_payload: bytes, extra_bytes: int):
        """Verifies that oversized buffers with trailing garbage raise AssertionError."""
        oversized = valid_payload + (b"\x00" * extra_bytes)
        with pytest.raises(AssertionError, match="Size mismatch"):
            parse_binary_payload(oversized)

    @pytest.mark.parametrize("field_idx, bad_offset", [
        (6, 65),   # offset_positions odd (not 4-byte aligned)
        (7, 101),  # offset_scores not 4-byte aligned
        (8, 103),  # offset_prices not 4-byte aligned
        (9, 105),  # offset_clusters not 2-byte aligned
        (10, 107), # offset_regions not 2-byte aligned
        (11, 109), # offset_neighbors not 4-byte aligned
    ])
    def test_misaligned_section_offsets_rejection(
        self, valid_payload: bytes, field_idx: int, bad_offset: int
    ):
        """Verifies that misaligned section offsets in the header raise AssertionError."""
        tampered = bytearray(valid_payload)
        offset_pos = field_idx * 4
        tampered[offset_pos : offset_pos + 4] = struct.pack("<I", bad_offset)
        with pytest.raises(AssertionError, match="not .* aligned"):
            parse_binary_payload(bytes(tampered))

    def test_missing_file_handling(self, tmp_path: Path):
        """Verifies load_binary_file and load_companion_metadata_json raise FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            load_binary_file(tmp_path / "missing.bin")
        with pytest.raises(FileNotFoundError):
            load_companion_metadata_json(tmp_path / "missing.json")

    def test_serialization_input_shape_and_length_mismatches(self):
        """Verifies that serialize_binary_payload enforces dimensional invariants."""
        n = 10
        pos = np.zeros((n, 3), dtype=np.float32)
        scores = np.zeros(n, dtype=np.float32)
        prices = np.zeros(n, dtype=np.float32)
        clusters = np.zeros(n, dtype=np.uint16)
        regions = np.zeros(n, dtype=np.uint16)
        neighbors = np.zeros((n, 5), dtype=np.uint32)

        # Length mismatch in scores
        with pytest.raises(AssertionError, match="scores count mismatch"):
            serialize_binary_payload(pos, scores[:n - 1], prices, clusters, regions, neighbors)

        # Shape mismatch in positions (e.g. 2D instead of 3D)
        with pytest.raises(AssertionError, match="Invalid positions shape"):
            serialize_binary_payload(np.zeros((n, 2), dtype=np.float32), scores, prices, clusters, regions, neighbors)

        # Shape mismatch in neighbors (e.g. 4 neighbors instead of 5)
        with pytest.raises(AssertionError, match="Invalid neighbors shape"):
            serialize_binary_payload(pos, scores, prices, clusters, regions, np.zeros((n, 4), dtype=np.uint32))


# ---------------------------------------------------------------------------
# Test Suite 3: Large Wine Indices & 32-bit Index Resilience
# ---------------------------------------------------------------------------

class TestLargeWineIndicesAnd32BitResilience:
    """Stress-tests neighbor indices > 65535, verifying complete immunity to 16-bit truncation."""

    def test_production_neighbor_indices_exceed_uint16(self):
        """
        Verifies that production dataset actually contains indices > 65535,
        demonstrating that uint32 is strictly required and correctly preserved.
        """
        bin_path = Path(OUTPUT_BIN_PATH)
        hdr, _, _, _, _, _, twins = load_binary_file(bin_path)

        assert twins.dtype == np.uint32, f"Neighbors must be uint32, got {twins.dtype}"
        max_idx = int(np.max(twins))
        min_idx = int(np.min(twins))
        high_idx_count = int(np.sum(twins > 65535))

        # Max index in dataset must be within valid record range [0, 129970]
        assert max_idx < RECORD_COUNT, f"Neighbor index {max_idx} exceeds max record {RECORD_COUNT - 1}"
        assert min_idx >= 0, f"Negative neighbor index found: {min_idx}"

        # Confirm a substantial portion of neighbor indices exceed 16-bit uint16 max (65,535)
        assert high_idx_count > 250_000, (
            f"Expected > 250,000 indices exceeding 65535, found {high_idx_count}"
        )
        assert max_idx > 129_000, f"Expected max index near 129,970, got {max_idx}"

    def test_no_16bit_wraparound_at_boundaries(self):
        """
        Constructs explicit edge cases around 16-bit boundary:
        65534, 65535 (uint16 max), 65536 (would wrap to 0), 129970 (would wrap to 64434).
        Asserts that deserialization preserves the exact 32-bit integer values.
        """
        n = 2
        pos = np.zeros((n, 3), dtype=np.float32)
        scores = np.full(n, 90.0, dtype=np.float32)
        prices = np.full(n, 30.0, dtype=np.float32)
        clusters = np.zeros(n, dtype=np.uint16)
        regions = np.zeros(n, dtype=np.uint16)

        test_neighbors = np.array([
            [65534, 65535, 65536, 100000, 129970],
            [129969, 129970, 65536, 65535, 0],
        ], dtype=np.uint32)

        payload = serialize_binary_payload(pos, scores, prices, clusters, regions, test_neighbors)
        _, _, _, _, _, _, deserialized = parse_binary_payload(payload)

        assert deserialized.dtype == np.uint32
        assert np.array_equal(deserialized, test_neighbors)

        # Explicitly verify the values that would fail under uint16
        assert deserialized[0, 2] == 65536, "65536 wrapped or truncated!"
        assert deserialized[0, 4] == 129970, "129970 wrapped or truncated!"
        assert deserialized[1, 1] == 129970, "129970 wrapped or truncated!"

    def test_production_neighbor_graph_invariants(self):
        """
        Validates graph topological invariants on production twins:
        - No self-loops: twin[i, m] != i for all i and m
        - Distinct neighbors: all 5 neighbors per row are strictly unique
        - Valid bounds: 0 <= twin[i, m] < RECORD_COUNT
        """
        bin_path = Path(OUTPUT_BIN_PATH)
        hdr, _, _, _, _, _, twins = load_binary_file(bin_path)
        n = hdr["record_count"]

        # Check self-loops
        row_indices = np.arange(n, dtype=np.uint32)[:, None]
        self_loops = np.any(twins == row_indices, axis=1)
        self_loop_count = int(np.sum(self_loops))
        assert self_loop_count == 0, f"Found {self_loop_count} self-loops in production twins"

        # Check distinct neighbors per row
        sorted_twins = np.sort(twins, axis=1)
        duplicates = np.any(sorted_twins[:, :-1] == sorted_twins[:, 1:], axis=1)
        duplicate_count = int(np.sum(duplicates))
        assert duplicate_count == 0, f"Found {duplicate_count} duplicate neighbor rows"


# ---------------------------------------------------------------------------
# Test Suite 4: Companion Metadata JSON Integrity & Sanity
# ---------------------------------------------------------------------------

class TestCompanionMetadataJsonIntegrity:
    """Validates companion JSON metadata completeness, aroma terms, and character sanity."""

    @pytest.fixture(scope="module")
    def production_meta(self) -> Dict:
        """Loads production wine_meta.json once for the class."""
        meta_path = Path(OUTPUT_META_PATH)
        assert meta_path.exists(), f"Metadata file missing at {meta_path}"
        return load_companion_metadata_json(meta_path)

    def test_companion_json_structure_and_counts(self, production_meta: Dict):
        """Verifies root keys and exact record/cluster counts."""
        expected_keys = {"version", "record_count", "cluster_count", "clusters", "regions", "wines"}
        assert expected_keys.issubset(production_meta.keys())

        assert production_meta["record_count"] == RECORD_COUNT
        assert production_meta["cluster_count"] == len(production_meta["clusters"])
        assert len(production_meta["wines"]) == RECORD_COUNT
        assert len(production_meta["regions"]) == 1614

    def test_every_cluster_has_top_aroma_terms(self, production_meta: Dict):
        """Verifies every macro cluster has non-empty top aroma terms and valid metrics."""
        clusters = production_meta["clusters"]
        assert len(clusters) == production_meta["cluster_count"]

        total_wines_accounted = 0
        for c in clusters:
            assert "id" in c and isinstance(c["id"], int)
            assert "name" in c and len(c["name"]) > 0
            assert "title" in c and len(c["title"]) > 0
            assert "grape_variety_dominant" in c and len(c["grape_variety_dominant"]) > 0

            # Aromas top must be populated
            aromas = c.get("aromas_top", [])
            assert isinstance(aromas, list), f"Cluster {c['id']} aromas_top must be list"
            assert len(aromas) >= 3, f"Cluster {c['id']} has fewer than 3 aromas: {aromas}"
            for term in aromas:
                assert isinstance(term, str) and len(term.strip()) > 0, (
                    f"Cluster {c['id']} has empty aroma term: {term}"
                )

            # Metrics
            assert 80.0 <= c["avg_points"] <= 100.0
            assert c["avg_price"] > 0
            assert c["count"] > 0
            total_wines_accounted += c["count"]

        assert total_wines_accounted == RECORD_COUNT, (
            f"Cluster count sum {total_wines_accounted} != {RECORD_COUNT}"
        )

    def test_wine_titles_and_wineries_character_sanity(self, production_meta: Dict):
        """
        Validates all 129,971 wine records:
        - Titles and wineries are populated (non-empty, non-null).
        - No Unicode replacement characters (U+FFFD).
        - No unescaped ASCII control characters (< 32, except tab/newline/cr).
        - Points within sommelier scale [80, 100].
        - Prices are positive numbers.
        """
        wines = production_meta["wines"]
        assert len(wines) == RECORD_COUNT

        for i, w in enumerate(wines):
            title = w.get("title")
            winery = w.get("winery")
            points = w.get("points")
            price = w.get("price")

            # Non-empty and non-null
            assert title is not None and len(str(title).strip()) > 0, f"Wine {i} has empty title"
            assert winery is not None and len(str(winery).strip()) > 0, f"Wine {i} has empty winery"

            # No Unicode replacement characters
            assert "\ufffd" not in str(title), f"Wine {i} has U+FFFD in title: {title}"
            assert "\ufffd" not in str(winery), f"Wine {i} has U+FFFD in winery: {winery}"

            # No control characters
            assert not any(ord(c) < 32 and c not in "\t\n\r" for c in str(title)), (
                f"Wine {i} title contains control character"
            )
            assert not any(ord(c) < 32 and c not in "\t\n\r" for c in str(winery)), (
                f"Wine {i} winery contains control character"
            )

            # Validity ranges
            assert 80 <= points <= 100, f"Wine {i} invalid points: {points}"
            assert price > 0, f"Wine {i} non-positive price: {price}"
            assert 0 <= w["cluster_id"] < production_meta["cluster_count"]
            assert 0 <= w["region_id"] < len(production_meta["regions"])
