"""
data_pipeline/config.py

Central configuration, schema constants, and default hyper-parameters for
the Wine Review 3D WebGL Data Visualization ML Pipeline.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List

# ---------------------------------------------------------------------------
# Physical Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw" / "winemag-data-130k-v2.csv"
OUTPUT_BIN_PATH = PROJECT_ROOT / "frontend" / "public" / "wine_data.bin"
OUTPUT_META_PATH = PROJECT_ROOT / "frontend" / "public" / "wine_meta.json"
DATA_DIR = PROJECT_ROOT / "data"

# ---------------------------------------------------------------------------
# Binary Serialization Contract (PROJECT.md § Interface Contracts)
# ---------------------------------------------------------------------------
MAGIC_NUMBER = 0x454E4957  # Little-endian 'WINE' (ASCII 0x57, 0x49, 0x4E, 0x45)
SCHEMA_VERSION = 1
HEADER_SIZE = 64
K_NEIGHBORS = 5
DEFAULT_K_CLUSTERS = 14
RECORD_COUNT = 129971
DEFAULT_PRICE_FALLBACK = 25.0

# ---------------------------------------------------------------------------
# Clustering & ML Defaults (Gen 6 Upgraded Sensory Pipeline)
# ---------------------------------------------------------------------------
K_MIN = 8
K_MAX = 16  # Gen 6 dynamic range: strictly [8, 16]
CLUSTERING_RANDOM_STATE = 42
MINIBATCH_SIZE = 4096
MINIBATCH_MAX_ITER = 100
MINIBATCH_N_INIT = 3
SILHOUETTE_SAMPLE_SIZE = 5000

# Viability Guardrails
PROD_MIN_CLUSTER_SIZE = 1000
PROD_MAX_CLUSTER_SHARE = 0.60
PILOT_MIN_CLUSTER_SIZE = 10

# ---------------------------------------------------------------------------
# Schema Columns
# ---------------------------------------------------------------------------
REQUIRED_CSV_COLUMNS: List[str] = [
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

ESSENTIAL_PIPELINE_COLUMNS: List[str] = [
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

CATEGORICAL_FILL_COLS: List[str] = [
    "country",
    "province",
    "region_1",
    "variety",
    "winery",
    "title",
    "designation",
]
