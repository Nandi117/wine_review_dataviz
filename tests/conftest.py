"""
Shared fixtures, contract definitions, and reference oracles for testing
the 3D WebGL Wine Review Data Visualization pipeline and binary serialization.
"""

from __future__ import annotations

import os
import struct
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import numpy as np
import pandas as pd
import pytest

# ---------------------------------------------------------------------------
# Constants & Contract Specifications (Derived from PROJECT.md & spec_report.md)
# ---------------------------------------------------------------------------

MAGIC_NUMBER = 0x454E4957  # Little-endian 'WINE' (0x454E4957)
HEADER_SIZE = 64
SCHEMA_VERSION = 1
K_NEIGHBORS = 5
DEFAULT_K_CLUSTERS = 14
RECORD_COUNT_FULL = 129971

REQUIRED_CSV_COLUMNS = [
    "country",
    "description",
    "designation",
    "points",
    "price",
    "province",
    "region_1",
    "region_2",
    "title",
    "variety",
    "winery",
]

ESSENTIAL_PIPELINE_COLUMNS = [
    "title",
    "country",
    "province",
    "region_1",
    "variety",
    "winery",
    "points",
    "price",
    "description",
]

# Canonical Sommelier Aroma Lexicon terms across standard wine wheel families
CANONICAL_AROMA_LEXICON: Dict[str, List[str]] = {
    "fruity_berry": [
        "blackberry", "black cherry", "raspberry", "cassis berry", "dark plum",
        "strawberry", "blueberry", "cranberry", "red currant", "black currant"
    ],
    "fruity_tree_citrus": [
        "green apple", "meyer lemon", "yellow peach", "crisp pear", "grapefruit",
        "lime zest", "blood orange", "asian pear", "golden apple", "lemon peel"
    ],
    "fruity_tropical": [
        "ripe pineapple", "passion fruit", "mango", "papaya", "lychee",
        "guava", "kiwi fruit", "melon"
    ],
    "fruity_dried": [
        "dried fig", "raisin", "prune", "dried cherry", "date fruit"
    ],
    "floral": [
        "orange blossom", "white floral", "dried violet", "honeysuckle", "rose petal",
        "jasmine", "elderflower", "lavender", "acacia blossom", "chamomile"
    ],
    "spicy": [
        "black pepper", "white pepper", "baking spice", "clove", "cinnamon",
        "star anise", "nutmeg", "cardamom", "licorice", "sweet tobacco"
    ],
    "vegetative_herbal": [
        "dried herb", "bell pepper", "fresh cut grass", "green tea", "eucalyptus",
        "mint leaf", "rosemary", "thyme", "sage", "lemongrass"
    ],
    "earthy_mineral": [
        "crushed gravel", "wet stone", "forest floor", "pencil lead", "flint",
        "chalky mineral", "damp earth", "truffle", "mushroom", "slate"
    ],
    "oak_aging": [
        "french oak", "american oak", "vanilla bean", "cigar box", "toasted oak",
        "caramel", "espresso bean", "dark chocolate", "cocoa powder", "cedar wood"
    ],
}


# ---------------------------------------------------------------------------
# Reference Helpers & Contract Assertions
# ---------------------------------------------------------------------------

def calculate_expected_file_size(n_records: int) -> int:
    """Computes exact expected binary size in bytes: 64 + 44 * N."""
    return HEADER_SIZE + 44 * n_records


def calculate_expected_offsets(n_records: int) -> Dict[str, int]:
    """Computes section byte offsets according to the 64-byte header contract."""
    return {
        "positions": 64,
        "scores": 64 + 12 * n_records,
        "prices": 64 + 16 * n_records,
        "clusters": 64 + 20 * n_records,
        "regions": 64 + 22 * n_records,
        "neighbors": 64 + 24 * n_records,
    }


def pack_reference_binary(
    positions: np.ndarray,
    scores: np.ndarray,
    prices: np.ndarray,
    cluster_ids: np.ndarray,
    region_ids: np.ndarray,
    neighbor_indices: np.ndarray,
    cluster_count: int = DEFAULT_K_CLUSTERS,
    version: int = SCHEMA_VERSION,
    magic: int = MAGIC_NUMBER,
) -> bytes:
    """
    Serializes wine data into the authoritative 64-byte header zero-parse binary format.
    All sections are contiguous and 4-byte aligned.
    """
    n = len(positions)
    assert len(scores) == n
    assert len(prices) == n
    assert len(cluster_ids) == n
    assert len(region_ids) == n
    assert len(neighbor_indices) == n

    offsets = calculate_expected_offsets(n)

    # 64-byte Header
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
    # 0x30..0x3F: reserved 16 bytes (4 x uint32)
    header = struct.pack(
        "<IIIIIIIIIIIIIIII",
        magic,
        version,
        n,
        cluster_count,
        K_NEIGHBORS,
        0,  # flags
        offsets["positions"],
        offsets["scores"],
        offsets["prices"],
        offsets["clusters"],
        offsets["regions"],
        offsets["neighbors"],
        0, 0, 0, 0,  # reserved
    )
    assert len(header) == 64

    # Contiguous section data
    pos_bytes = positions.astype("<f4").tobytes()
    scores_bytes = scores.astype("<f4").tobytes()
    prices_bytes = prices.astype("<f4").tobytes()
    clusters_bytes = cluster_ids.astype("<u2").tobytes()
    regions_bytes = region_ids.astype("<u2").tobytes()
    neighbors_bytes = neighbor_indices.astype("<u4").tobytes()

    payload = header + pos_bytes + scores_bytes + prices_bytes + clusters_bytes + regions_bytes + neighbors_bytes
    assert len(payload) == calculate_expected_file_size(n)
    return payload


def unpack_reference_binary(
    buffer: bytes,
) -> Tuple[Dict[str, Any], np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Unpacks a binary payload using the contract specification.
    Returns (header_dict, positions, scores, prices, cluster_ids, region_ids, neighbors).
    """
    assert len(buffer) >= 64, "Buffer too short for 64-byte header"
    header_fields = struct.unpack("<IIIIIIIIIIIIIIII", buffer[:64])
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

    n = header["record_count"]
    expected_size = calculate_expected_file_size(n)
    assert len(buffer) == expected_size, f"Size mismatch: got {len(buffer)}, expected {expected_size}"

    # Extract typed arrays using exact offsets
    off_pos = header["offset_positions"]
    off_scores = header["offset_scores"]
    off_prices = header["offset_prices"]
    off_clusters = header["offset_clusters"]
    off_regions = header["offset_regions"]
    off_neighbors = header["offset_neighbors"]

    positions = np.frombuffer(buffer, dtype="<f4", count=n * 3, offset=off_pos).reshape((n, 3))
    scores = np.frombuffer(buffer, dtype="<f4", count=n, offset=off_scores)
    prices = np.frombuffer(buffer, dtype="<f4", count=n, offset=off_prices)
    cluster_ids = np.frombuffer(buffer, dtype="<u2", count=n, offset=off_clusters)
    region_ids = np.frombuffer(buffer, dtype="<u2", count=n, offset=off_regions)
    neighbors = np.frombuffer(buffer, dtype="<u4", count=n * 5, offset=off_neighbors).reshape((n, 5))

    return header, positions, scores, prices, cluster_ids, region_ids, neighbors


# ---------------------------------------------------------------------------
# Pytest Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def raw_csv_path() -> Path:
    """Path to the real 130k raw wine reviews CSV."""
    p = Path("data/raw/winemag-data-130k-v2.csv")
    assert p.exists(), f"Raw CSV file not found at {p.resolve()}"
    return p


@pytest.fixture
def synthetic_wine_data() -> pd.DataFrame:
    """
    Creates a representative synthetic DataFrame containing 100 rows with:
    - Known varieties and regions
    - Missing prices for imputation testing
    - Sommelier aroma phrases embedded in descriptions
    - Known points distributions
    """
    np.random.seed(42)
    n = 100
    varieties = ["Pinot Noir", "Cabernet Sauvignon", "Chardonnay", "Sauvignon Blanc", "Syrah"]
    countries = ["US", "France", "Italy", "Spain", "Argentina"]
    provinces = ["California", "Bordeaux", "Tuscany", "Rioja", "Mendoza"]

    descriptions = [
        "Aromas of black cherry, french oak and a hint of baking spice.",
        "Crisp meyer lemon with green apple and wet stone on the mineral finish.",
        "Lush dark plum, vanilla bean and cigar box with fine tannins.",
        "Notes of white floral, orange blossom and ripe pineapple with crisp acidity.",
        "Crushed gravel, dried herb and black currant with earthy undertones.",
    ] * 20

    data = {
        "title": [f"Test Winery 2020 Estate Wine #{i}" for i in range(n)],
        "country": [countries[i % len(countries)] for i in range(n)],
        "province": [provinces[i % len(provinces)] for i in range(n)],
        "region_1": [f"Region {i % 10}" for i in range(n)],
        "region_2": [f"SubRegion {i % 5}" if i % 2 == 0 else None for i in range(n)],
        "variety": [varieties[i % len(varieties)] for i in range(n)],
        "winery": [f"Winery {i % 15}" for i in range(n)],
        "designation": [f"Reserve {i}" if i % 3 == 0 else None for i in range(n)],
        "points": np.random.randint(80, 101, size=n).astype(int),
        "price": [float(np.random.randint(15, 120)) if i % 10 != 0 else np.nan for i in range(n)],
        "description": descriptions,
    }
    return pd.DataFrame(data)


@pytest.fixture
def synthetic_pipeline_arrays() -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Generates synthetic NumPy arrays conforming to all pipeline shapes and invariants:
    - positions: (100, 3) bounded within unit sphere ||r|| <= 1.0
    - scores: (100,) in [80, 100]
    - prices: (100,) in [10, 500]
    - cluster_ids: (100,) in [0, 13]
    - region_ids: (100,) in [0, 49]
    - neighbors: (100, 5) with strictly no self-loops and distinct indices
    """
    np.random.seed(1337)
    n = 100

    # Positions inside unit sphere
    raw_pos = np.random.normal(0, 1, size=(n, 3)).astype(np.float32)
    norms = np.linalg.norm(raw_pos, axis=1, keepdims=True)
    radii = np.random.uniform(0.1, 0.95, size=(n, 1)).astype(np.float32)
    positions = (raw_pos / norms * radii).astype(np.float32)

    scores = np.random.uniform(80.0, 100.0, size=n).astype(np.float32)
    prices = np.random.exponential(scale=35.0, size=n).astype(np.float32) + 10.0
    cluster_ids = np.random.randint(0, DEFAULT_K_CLUSTERS, size=n).astype(np.uint16)
    region_ids = np.random.randint(0, 50, size=n).astype(np.uint16)

    # Neighbors: 5 distinct indices per row, none equal to row index i
    neighbors = np.zeros((n, 5), dtype=np.uint32)
    for i in range(n):
        candidates = [idx for idx in range(n) if idx != i]
        selected = np.random.choice(candidates, size=5, replace=False)
        neighbors[i] = selected.astype(np.uint32)

    return positions, scores, prices, cluster_ids, region_ids, neighbors
