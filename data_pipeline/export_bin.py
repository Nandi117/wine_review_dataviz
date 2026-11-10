"""
data_pipeline/export_bin.py

Zero-Parse Binary Buffer (.bin) and Companion Metadata (.json) Serialization.
Fulfills Milestone 2 Features 8 & 9:
- Exports custom 4-byte aligned little-endian binary buffer (Float32Array/Uint16Array/Uint32Array)
- 64-byte Header layout (magic 0x454E4957 'WINE', version 1, exact section offsets)
- Contiguous columnar sections: positions (12N), scores (4N), prices (4N),
  cluster IDs (2N), region IDs (2N), neighbor indices (20N)
- Mathematical file size invariant: exactly 64 + 44*N bytes (~5.45 MB for N=129,971)
- Uint32Array neighbor indices strictly 4-byte aligned for any N
- Roundtrip byte-exact fidelity (< 1e-6 float precision, exact integer IDs)
- Companion metadata JSON generator (clusters, regions, and wine lookup tables)
"""

from __future__ import annotations

import json
import logging
import os
import struct
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

from data_pipeline.config import (
    DEFAULT_K_CLUSTERS,
    HEADER_SIZE,
    K_NEIGHBORS,
    MAGIC_NUMBER,
    OUTPUT_BIN_PATH,
    OUTPUT_META_PATH,
    RECORD_COUNT,
    SCHEMA_VERSION,
)

logger = logging.getLogger(__name__)

# Byte size per record across all columnar sections:
# 3 floats (12B) + 1 float (4B) + 1 float (4B) + 1 uint16 (2B) + 1 uint16 (2B) + 5 uint32 (20B) = 44B
BYTES_PER_RECORD = 44


# ---------------------------------------------------------------------------
# Section Offset & File Size Invariant Calculations
# ---------------------------------------------------------------------------

def calculate_offsets(n_records: int) -> Dict[str, int]:
    """
    Computes section byte offsets according to the 64-byte header contract.

    Section layout:
      0..63:           Header (64 bytes)
      64..64+12N-1:    Positions (Float32Array[3N])
      64+12N..64+16N-1: Scores (Float32Array[N])
      64+16N..64+20N-1: Prices (Float32Array[N])
      64+20N..64+22N-1: Cluster IDs (Uint16Array[N])
      64+22N..64+24N-1: Region IDs (Uint16Array[N])
      64+24N..64+44N-1: Neighbor Indices (Uint32Array[5N])

    Note: (64 + 24N) % 4 == 0 for ANY integer N, guaranteeing 4-byte alignment
    for the final Uint32Array neighbors section.
    """
    return {
        "positions": HEADER_SIZE,
        "scores": HEADER_SIZE + 12 * n_records,
        "prices": HEADER_SIZE + 16 * n_records,
        "clusters": HEADER_SIZE + 20 * n_records,
        "regions": HEADER_SIZE + 22 * n_records,
        "neighbors": HEADER_SIZE + 24 * n_records,
    }


def calculate_file_size(n_records: int) -> int:
    """Computes exact expected binary file size in bytes: 64 + 44 * N."""
    return HEADER_SIZE + BYTES_PER_RECORD * n_records


# ---------------------------------------------------------------------------
# Binary Serialization & Deserialization
# ---------------------------------------------------------------------------

def serialize_binary_payload(
    positions: np.ndarray,
    scores: np.ndarray,
    prices: np.ndarray,
    cluster_ids: np.ndarray,
    region_ids: np.ndarray,
    neighbor_indices: np.ndarray,
    cluster_count: int = DEFAULT_K_CLUSTERS,
    version: int = SCHEMA_VERSION,
    magic: int = MAGIC_NUMBER,
    flags: int = 0,
) -> bytes:
    """
    Serializes wine dataset arrays into the authoritative 64-byte header zero-parse binary format.

    Args:
        positions: (N, 3) float32 coordinates inside unit sphere.
        scores: (N,) float32 review points.
        prices: (N,) float32 imputed wine prices.
        cluster_ids: (N,) uint16 macro cluster IDs.
        region_ids: (N,) uint16 geographic region IDs.
        neighbor_indices: (N, 5) uint32 nearest neighbor indices.
        cluster_count: Number of macro clusters k.
        version: Schema version (default: 1).
        magic: File magic number (default: 0x454E4957).
        flags: Bitfield flags (default: 0).

    Returns:
        Exact bytes buffer of length 64 + 44 * N.
    """
    n = len(positions)
    assert len(scores) == n, f"scores count mismatch: {len(scores)} != {n}"
    assert len(prices) == n, f"prices count mismatch: {len(prices)} != {n}"
    assert len(cluster_ids) == n, f"cluster_ids count mismatch: {len(cluster_ids)} != {n}"
    assert len(region_ids) == n, f"region_ids count mismatch: {len(region_ids)} != {n}"
    assert len(neighbor_indices) == n, f"neighbor_indices count mismatch: {len(neighbor_indices)} != {n}"

    # Verify dimensional shapes
    assert positions.shape == (n, 3) or positions.size == n * 3, f"Invalid positions shape: {positions.shape}"
    assert neighbor_indices.shape == (n, 5) or neighbor_indices.size == n * 5, f"Invalid neighbors shape: {neighbor_indices.shape}"

    offsets = calculate_offsets(n)

    # 64-byte Header (16 x uint32, little-endian)
    # 0x00: magic (uint32)
    # 0x04: version (uint32)
    # 0x08: record_count (uint32)
    # 0x0C: cluster_count (uint32)
    # 0x10: k_neighbors (uint32)
    # 0x14: flags (uint32)
    # 0x18: offset_positions (uint32)
    # 0x1C: offset_scores (uint32)
    # 0x20: offset_prices (uint32)
    # 0x24: offset_clusters (uint32)
    # 0x28: offset_regions (uint32)
    # 0x2C: offset_neighbors (uint32)
    # 0x30..0x3F: reserved 16 bytes (4 x uint32 zeroes)
    header = struct.pack(
        "<IIIIIIIIIIIIIIII",
        magic,
        version,
        n,
        cluster_count,
        K_NEIGHBORS,
        flags,
        offsets["positions"],
        offsets["scores"],
        offsets["prices"],
        offsets["clusters"],
        offsets["regions"],
        offsets["neighbors"],
        0, 0, 0, 0,  # reserved
    )
    assert len(header) == HEADER_SIZE, f"Header size mismatch: {len(header)} != {HEADER_SIZE}"

    # Contiguous section data (strictly little-endian)
    pos_bytes = np.ascontiguousarray(positions, dtype="<f4").tobytes()
    scores_bytes = np.ascontiguousarray(scores, dtype="<f4").tobytes()
    prices_bytes = np.ascontiguousarray(prices, dtype="<f4").tobytes()
    clusters_bytes = np.ascontiguousarray(cluster_ids, dtype="<u2").tobytes()
    regions_bytes = np.ascontiguousarray(region_ids, dtype="<u2").tobytes()
    neighbors_bytes = np.ascontiguousarray(neighbor_indices, dtype="<u4").tobytes()

    payload = (
        header
        + pos_bytes
        + scores_bytes
        + prices_bytes
        + clusters_bytes
        + regions_bytes
        + neighbors_bytes
    )

    expected_size = calculate_file_size(n)
    assert len(payload) == expected_size, f"Payload size {len(payload)} != expected {expected_size}"
    return payload


def parse_binary_payload(
    buffer: bytes,
) -> Tuple[Dict[str, Any], np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Parses a binary payload according to the 64-byte header contract.

    Args:
        buffer: Raw bytes buffer of a .bin file.

    Returns:
        header: Dictionary containing metadata header fields.
        positions: (N, 3) float32 coordinates.
        scores: (N,) float32 review points.
        prices: (N,) float32 wine prices.
        cluster_ids: (N,) uint16 cluster assignments.
        region_ids: (N,) uint16 region assignments.
        neighbor_indices: (N, 5) uint32 top-5 nearest neighbors.

    Raises:
        AssertionError: If header magic is invalid, buffer is truncated, or lengths mismatch.
    """
    assert len(buffer) >= HEADER_SIZE, f"Buffer too short ({len(buffer)} bytes) for {HEADER_SIZE}-byte header"

    header_fields = struct.unpack("<IIIIIIIIIIIIIIII", buffer[:HEADER_SIZE])
    header = {
        "magic": header_fields[0],
        "version": header_fields[1],
        "record_count": header_fields[2],
        "cluster_count": header_fields[3],
        "k_neighbors": header_fields[4],
        "flags": header_fields[5],
        "offset_positions": header_fields[6],
        "offset_scores": header_fields[7],
        "offset_prices": header_fields[8],
        "offset_clusters": header_fields[9],
        "offset_regions": header_fields[10],
        "offset_neighbors": header_fields[11],
    }

    assert header["magic"] == MAGIC_NUMBER, f"Magic mismatch: expected 0x{MAGIC_NUMBER:08X}, got 0x{header['magic']:08X}"
    assert header["version"] == SCHEMA_VERSION, f"Version mismatch: expected {SCHEMA_VERSION}, got {header['version']}"

    n = header["record_count"]
    expected_size = calculate_file_size(n)
    assert len(buffer) == expected_size, f"Size mismatch: buffer is {len(buffer)} bytes, expected {expected_size}"

    # Extract typed arrays using exact offsets
    off_pos = header["offset_positions"]
    off_scores = header["offset_scores"]
    off_prices = header["offset_prices"]
    off_clusters = header["offset_clusters"]
    off_regions = header["offset_regions"]
    off_neighbors = header["offset_neighbors"]

    # Verify offset alignments for safety
    assert off_pos % 4 == 0, f"Offset positions {off_pos} not 4-byte aligned"
    assert off_scores % 4 == 0, f"Offset scores {off_scores} not 4-byte aligned"
    assert off_prices % 4 == 0, f"Offset prices {off_prices} not 4-byte aligned"
    assert off_clusters % 2 == 0, f"Offset clusters {off_clusters} not 2-byte aligned"
    assert off_regions % 2 == 0, f"Offset regions {off_regions} not 2-byte aligned"
    assert off_neighbors % 4 == 0, f"Offset neighbors {off_neighbors} not 4-byte aligned"

    positions = np.frombuffer(buffer, dtype="<f4", count=n * 3, offset=off_pos).reshape((n, 3))
    scores = np.frombuffer(buffer, dtype="<f4", count=n, offset=off_scores)
    prices = np.frombuffer(buffer, dtype="<f4", count=n, offset=off_prices)
    cluster_ids = np.frombuffer(buffer, dtype="<u2", count=n, offset=off_clusters)
    region_ids = np.frombuffer(buffer, dtype="<u2", count=n, offset=off_regions)
    neighbors = np.frombuffer(buffer, dtype="<u4", count=n * 5, offset=off_neighbors).reshape((n, 5))

    return header, positions, scores, prices, cluster_ids, region_ids, neighbors


# ---------------------------------------------------------------------------
# File I/O Utilities
# ---------------------------------------------------------------------------

def export_binary_file(
    output_path: Union[str, Path],
    positions: np.ndarray,
    scores: np.ndarray,
    prices: np.ndarray,
    cluster_ids: np.ndarray,
    region_ids: np.ndarray,
    neighbor_indices: np.ndarray,
    cluster_count: int = DEFAULT_K_CLUSTERS,
    atomic: bool = True,
) -> int:
    """
    Serializes arrays and writes binary file directly to disk with atomic safety.

    Args:
        output_path: Destination .bin file path.
        positions: (N, 3) coordinates.
        scores: (N,) review points.
        prices: (N,) wine prices.
        cluster_ids: (N,) cluster IDs.
        region_ids: (N,) region IDs.
        neighbor_indices: (N, 5) nearest neighbor indices.
        cluster_count: Number of clusters.
        atomic: Whether to write via temporary file before atomic rename.

    Returns:
        Number of bytes written.
    """
    dest_path = Path(output_path).resolve()
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    payload = serialize_binary_payload(
        positions=positions,
        scores=scores,
        prices=prices,
        cluster_ids=cluster_ids,
        region_ids=region_ids,
        neighbor_indices=neighbor_indices,
        cluster_count=cluster_count,
    )

    if atomic:
        temp_path = dest_path.with_suffix(".bin.tmp")
        temp_path.write_bytes(payload)
        try:
            temp_path.replace(dest_path)
        except OSError:
            import time
            time.sleep(0.5)
            try:
                temp_path.replace(dest_path)
            except OSError:
                dest_path.write_bytes(payload)
                if temp_path.exists():
                    try:
                        temp_path.unlink()
                    except OSError:
                        pass
    else:
        dest_path.write_bytes(payload)

    logger.info("Successfully exported binary payload to %s (%d bytes)", dest_path, len(payload))
    return len(payload)


def load_binary_file(
    input_path: Union[str, Path],
) -> Tuple[Dict[str, Any], np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Reads a .bin file from disk and parses its payload."""
    p = Path(input_path).resolve()
    if not p.exists():
        raise FileNotFoundError(f"Binary file not found at {p}")
    buffer = p.read_bytes()
    return parse_binary_payload(buffer)


# ---------------------------------------------------------------------------
# Region Encoding & Companion Metadata JSON
# ---------------------------------------------------------------------------

def build_region_encoding(
    df: pd.DataFrame,
) -> Tuple[np.ndarray, List[Dict[str, Any]], Dict[Tuple[str, str, str], int]]:
    """
    Generates compact uint16 region IDs and companion lookup table.

    Groups records by (country, province, region_1), sorting deterministically
    to produce stable, contiguous integer IDs within [0, 65535].

    Returns:
        region_ids: (N,) array of np.uint16.
        regions_list: List of region dicts for JSON export.
        region_map: Lookup dictionary mapping (country, province, region_1) -> region_id.
    """
    countries = df["country"].fillna("Unknown").astype(str)
    provinces = df["province"].fillna("Unknown").astype(str)
    region1s = df["region_1"].fillna("Unknown").astype(str)

    unique_tuples = sorted(set(zip(countries, provinces, region1s)))
    region_map: Dict[Tuple[str, str, str], int] = {t: idx for idx, t in enumerate(unique_tuples)}

    assert len(unique_tuples) < 65536, f"Region count {len(unique_tuples)} exceeds uint16 max"

    # Map each record
    keys = list(zip(countries, provinces, region1s))
    region_ids = np.array([region_map[k] for k in keys], dtype=np.uint16)

    regions_list = [
        {"id": idx, "country": c, "province": p, "region_1": r}
        for (c, p, r), idx in region_map.items()
    ]

    return region_ids, regions_list, region_map


def build_companion_metadata(
    df: pd.DataFrame,
    cluster_profiles: List[Any],
    regions_list: List[Dict[str, Any]],
    aroma_tags: Optional[List[List[str]]] = None,
    version: int = SCHEMA_VERSION,
) -> Dict[str, Any]:
    """
    Compiles companion JSON metadata adhering to PROJECT.md and frontend contract.

    Schema:
    - version: int
    - record_count: int
    - cluster_count: int
    - clusters: List[ClusterDict] with keys: id, name, title, grape_variety_dominant, aromas_top, avg_points, avg_price, count
    - regions: List[RegionDict] with keys: id, country, province, region_1
    - wines: List[WineSummaryDict] with keys: id, title, winery, variety, points, price, cluster_id, region_id, description, aroma_tags
    """
    n = len(df)
    k = len(cluster_profiles)

    # Format clusters
    clusters_json = []
    for p in cluster_profiles:
        # Support ClusterProfile dataclass or dictionary
        c_id = getattr(p, "id", None) if not isinstance(p, dict) else p.get("id")
        title = getattr(p, "title", "") if not isinstance(p, dict) else p.get("title", p.get("name", ""))
        dom_var = getattr(p, "dominant_variety", "Unknown") if not isinstance(p, dict) else p.get("grape_variety_dominant", "Unknown")
        dom_type = getattr(p, "dominant_type", "Unknown") if not isinstance(p, dict) else p.get("dominant_type", "Unknown")
        avg_pts = getattr(p, "avg_points", 88.0) if not isinstance(p, dict) else p.get("avg_points", 88.0)
        med_pts = getattr(p, "median_points", 88.0) if not isinstance(p, dict) else p.get("median_points", 88.0)
        avg_prc = getattr(p, "avg_price", 25.0) if not isinstance(p, dict) else p.get("avg_price", 25.0)
        med_prc = getattr(p, "median_price", 25.0) if not isinstance(p, dict) else p.get("median_price", 25.0)
        count = getattr(p, "count", 0) if not isinstance(p, dict) else p.get("count", 0)
        pct = getattr(p, "percentage", 0.0) if not isinstance(p, dict) else p.get("percentage", 0.0)

        raw_aromas = getattr(p, "top_aromas", []) if not isinstance(p, dict) else p.get("aromas_top", p.get("top_aromas", []))
        aromas_clean: List[str] = []
        for item in raw_aromas:
            if isinstance(item, dict):
                aromas_clean.append(str(item.get("term", "")))
            elif isinstance(item, str):
                aromas_clean.append(item)

        color_val = getattr(p, "color", "") if not isinstance(p, dict) else p.get("color", "")
        if not color_val:
            from data_pipeline.clustering import compute_cluster_aroma_color
            color_val = compute_cluster_aroma_color(
                aromas=aromas_clean,
                dominant_variety=str(dom_var),
                dominant_type=str(dom_type),
                cluster_id=int(c_id),
            )

        clusters_json.append({
            "id": int(c_id),
            "name": str(title),
            "title": str(title),
            "grape_variety_dominant": str(dom_var),
            "dominant_type": str(dom_type),
            "aromas_top": aromas_clean,
            "color": str(color_val),
            "avg_points": round(float(avg_pts), 2),
            "median_points": round(float(med_pts), 1),
            "avg_price": round(float(avg_prc), 2),
            "median_price": round(float(med_prc), 2),
            "count": int(count),
            "percentage": round(float(pct), 2),
        })

    # Format wine summaries
    wines_json = []
    has_cluster = "cluster_id" in df.columns
    has_region = "region_id" in df.columns

    titles = df["title"].astype(str).tolist() if "title" in df.columns else [f"Wine #{i}" for i in range(n)]
    wineries = df["winery"].astype(str).tolist() if "winery" in df.columns else ["Unknown"] * n
    varieties = df["variety"].astype(str).tolist() if "variety" in df.columns else ["Unknown"] * n
    points = df["points"].astype(int).tolist() if "points" in df.columns else [88] * n
    prices = df["price"].astype(float).tolist() if "price" in df.columns else [25.0] * n
    descriptions = df["description"].astype(str).tolist() if "description" in df.columns else [""] * n
    c_ids = df["cluster_id"].astype(int).tolist() if has_cluster else [0] * n
    r_ids = df["region_id"].astype(int).tolist() if has_region else [0] * n

    for i in range(n):
        tags = aroma_tags[i] if aroma_tags is not None and i < len(aroma_tags) else []
        wines_json.append({
            "id": i,
            "title": titles[i],
            "winery": wineries[i],
            "variety": varieties[i],
            "points": points[i],
            "price": round(prices[i], 2),
            "cluster_id": c_ids[i],
            "region_id": r_ids[i],
            "description": descriptions[i],
            "aroma_tags": tags,
        })

    return {
        "version": version,
        "record_count": n,
        "cluster_count": k,
        "clusters": clusters_json,
        "regions": regions_list,
        "wines": wines_json,
    }


def export_companion_metadata_json(
    output_path: Union[str, Path],
    metadata_dict: Dict[str, Any],
    indent: Optional[int] = None,
    atomic: bool = True,
) -> int:
    """
    Serializes companion metadata dictionary to compact UTF-8 JSON.

    Args:
        output_path: Destination JSON file path.
        metadata_dict: Metadata dictionary from build_companion_metadata().
        indent: Indentation level (None for compact format).
        atomic: Whether to write atomically.

    Returns:
        Number of bytes written.
    """
    dest_path = Path(output_path).resolve()
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    # Use compact separators for high performance and minimal payload size
    separators = (",", ":") if indent is None else None
    json_bytes = json.dumps(metadata_dict, indent=indent, separators=separators, ensure_ascii=False).encode("utf-8")

    if atomic:
        temp_path = dest_path.with_suffix(".json.tmp")
        temp_path.write_bytes(json_bytes)
        try:
            temp_path.replace(dest_path)
        except OSError:
            import time
            time.sleep(0.5)
            try:
                temp_path.replace(dest_path)
            except OSError:
                dest_path.write_bytes(json_bytes)
                if temp_path.exists():
                    try:
                        temp_path.unlink()
                    except OSError:
                        pass
    else:
        dest_path.write_bytes(json_bytes)

    logger.info("Successfully exported metadata JSON to %s (%d bytes)", dest_path, len(json_bytes))
    return len(json_bytes)


def load_companion_metadata_json(
    input_path: Union[str, Path],
) -> Dict[str, Any]:
    """Loads companion JSON metadata from disk."""
    p = Path(input_path).resolve()
    if not p.exists():
        raise FileNotFoundError(f"Metadata file not found at {p}")
    return json.loads(p.read_text(encoding="utf-8"))
