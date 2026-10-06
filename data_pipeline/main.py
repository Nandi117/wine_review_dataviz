"""
data_pipeline/main.py

Master Pipeline CLI Orchestrator for 3D WebGL Wine Review Data Visualization.
Fulfills Milestone 2 Pipeline Execution:
- Executes end-to-end data processing from raw CSV to production assets:
  1. CSV Ingestion & Hierarchical Imputation (data_pipeline.ingest)
  2. UC Davis Aroma Wheel Lexicon NLP Filtering (data_pipeline.lexicon)
  3. Dense Vector Embeddings 384D (data_pipeline.embedding)
  4. Dynamic Macro Clustering k in [8, 20] & TF-IDF Labeling (data_pipeline.clustering)
  5. Intra-Cluster 3D Coordinates bounded within unit sphere ||r|| <= 1.0 (data_pipeline.umap_model)
  6. Sensory Twins Nearest Neighbor Graph (data_pipeline.neighbors)
  7. Region Encoding into uint16 IDs (data_pipeline.export_bin)
  8. Zero-Parse 4-byte Aligned Binary Buffer Export (data_pipeline.export_bin)
  9. Companion Metadata JSON Lookup Tables (data_pipeline.export_bin)
  10. Automated Self-Validation & Integrity Checks
- CLI invocation:
    python -m data_pipeline.main
    python -m data_pipeline.main --sample-size 5000 --fast
    python -m data_pipeline.main --output-bin frontend/public/wine_data.bin
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from data_pipeline.clustering import (
    ClusteringConfig,
    ClusterProfile,
    evaluate_optimal_k,
    extract_cluster_aromas,
    fit_macro_clusters,
    generate_cluster_profiles,
)
from data_pipeline.config import (
    CLUSTERING_RANDOM_STATE,
    DEFAULT_K_CLUSTERS,
    DEFAULT_PRICE_FALLBACK,
    K_MAX,
    K_MIN,
    K_NEIGHBORS,
    MAGIC_NUMBER,
    OUTPUT_BIN_PATH,
    OUTPUT_META_PATH,
    RAW_DATA_PATH,
    RECORD_COUNT,
    SCHEMA_VERSION,
)
from data_pipeline.embedding import compute_dense_embeddings
from data_pipeline.export_bin import (
    build_companion_metadata,
    build_region_encoding,
    calculate_file_size,
    export_binary_file,
    export_companion_metadata_json,
    load_binary_file,
    load_companion_metadata_json,
)
from data_pipeline.ingest import load_raw_data
from data_pipeline.lexicon import (
    AROMA_LEXICON,
    batch_extract_aroma_tags,
    extract_aroma_matrix,
)
from data_pipeline.neighbors import compute_sensory_twins
from data_pipeline.umap_model import (
    compute_intra_cluster_umap,
    normalize_to_unit_sphere,
)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("data_pipeline.main")


# ---------------------------------------------------------------------------
# Pipeline Execution Engine
# ---------------------------------------------------------------------------

def run_pipeline(
    raw_csv: Path = RAW_DATA_PATH,
    output_bin: Path = OUTPUT_BIN_PATH,
    output_meta: Path = OUTPUT_META_PATH,
    sample_size: Optional[int] = None,
    k_clusters: Optional[int] = None,
    fast: bool = False,
    random_state: int = CLUSTERING_RANDOM_STATE,
) -> Dict[str, Any]:
    """
    Executes the end-to-end data pipeline.

    Args:
        raw_csv: Path to input raw CSV file.
        output_bin: Destination path for zero-parse binary buffer.
        output_meta: Destination path for companion metadata JSON.
        sample_size: Optional row subsampling limit for fast testing.
        k_clusters: Fixed cluster count override.
        fast: Enable fast mode for rapid testing.
        random_state: Random state seed.

    Returns:
        Summary metrics dictionary.
    """
    start_time = time.time()
    logger.info("=" * 60)
    logger.info("Starting Wine Review 3D WebGL ML Data Pipeline")
    logger.info("Raw CSV: %s", raw_csv)
    logger.info("Output BIN: %s", output_bin)
    logger.info("Output META: %s", output_meta)
    logger.info("=" * 60)

    # Stage 1: Ingestion & Imputation
    logger.info("--- Stage 1: Data Ingestion & Imputation ---")
    df = load_raw_data(csv_path=raw_csv)
    if sample_size and sample_size < len(df):
        logger.info("Subsampling dataset to %d records...", sample_size)
        df = df.iloc[:sample_size].copy().reset_index(drop=True)
    n_records = len(df)
    logger.info("Loaded and sanitized %d records.", n_records)

    # Stage 2: Aroma Wheel Lexicon NLP Filtering
    logger.info("--- Stage 2: Aroma Wheel Lexicon NLP Filtering ---")
    aroma_sp, vocab = extract_aroma_matrix(df["description"])
    vocab_arr = np.array(vocab)
    indptr = aroma_sp.indptr
    indices = aroma_sp.indices

    aroma_tags: List[List[str]] = []
    for i in range(n_records):
        row_indices = indices[indptr[i] : indptr[i + 1]]
        aroma_tags.append(vocab_arr[row_indices].tolist())

    total_matches = sum(len(tags) for tags in aroma_tags)
    logger.info("Extracted %d aroma tags across %d records.", total_matches, n_records)

    # Stage 3: Semantic Dense Vector Embeddings (384D)
    logger.info("--- Stage 3: Semantic Dense Vector Embeddings (384D) ---")
    t0 = time.time()
    embeddings = compute_dense_embeddings(
        texts=df["description"],
        aroma_matrix=aroma_sp,
        embedding_dim=384,
        random_state=random_state,
        n_iter=2,
    )
    logger.info(
        "Generated dense embeddings shape %s (L2 norm: %.2f) in %.2fs",
        embeddings.shape,
        float(np.mean(np.linalg.norm(embeddings, axis=1))),
        time.time() - t0,
    )

    # Stage 4: Dynamic Macro Clustering & TF-IDF Auto-Labeling
    logger.info("--- Stage 4: Dynamic Macro Clustering & TF-IDF Labeling ---")
    clustering_config = ClusteringConfig(
        k_min=K_MIN,
        k_max=K_MAX,
        random_state=random_state,
        batch_size=1024 if fast else 4096,
        silhouette_sample_size=1000 if fast else 5000,
    )

    if k_clusters:
        optimal_k = k_clusters
        logger.info("Using user-specified k = %d", optimal_k)
    else:
        optimal_k, _ = evaluate_optimal_k(embeddings, config=clustering_config)
        logger.info("Dynamically evaluated optimal k = %d", optimal_k)

    cluster_labels = fit_macro_clusters(embeddings, k=optimal_k, config=clustering_config)
    cluster_ids = cluster_labels.astype(np.uint16)

    cluster_aromas = extract_cluster_aromas(df["description"], cluster_labels, top_n=8)
    cluster_profiles = generate_cluster_profiles(df, cluster_labels, cluster_aromas)
    logger.info("Generated %d sommelier cluster profiles.", len(cluster_profiles))

    # Stage 5: Intra-Cluster 3D Coordinates (Unit Sphere)
    logger.info("--- Stage 5: Intra-Cluster 3D Coordinates (Unit Sphere) ---")
    t0 = time.time()
    positions = compute_intra_cluster_umap(
        embeddings=embeddings,
        cluster_ids=cluster_ids,
        margin=0.95,
        random_state=random_state,
        n_epochs=50,
        pre_reduce_dim=64,
    )
    radii = np.linalg.norm(positions, axis=1)
    logger.info(
        "Computed 3D micro coordinates in %.2fs. Shape: %s, Max radius: %.4f <= 1.0",
        time.time() - t0,
        positions.shape,
        float(np.max(radii)),
    )

    # Stage 6: Sensory Twins Nearest Neighbor Graph
    logger.info("--- Stage 6: Sensory Twins Nearest Neighbor Graph ---")
    t0 = time.time()
    neighbor_indices = compute_sensory_twins(
        embeddings=embeddings,
        k_neighbors=K_NEIGHBORS,
        algorithm="auto",
        random_state=random_state,
    )
    logger.info(
        "Computed top-%d sensory twin graph in %.2fs. Shape: %s, Dtype: %s",
        K_NEIGHBORS,
        time.time() - t0,
        neighbor_indices.shape,
        neighbor_indices.dtype,
    )

    # Stage 7: Region ID Encoding
    logger.info("--- Stage 7: Region ID Encoding ---")
    region_ids, regions_list, _ = build_region_encoding(df)
    logger.info("Encoded %d unique geographic regions into uint16 IDs.", len(regions_list))

    # Stage 8: Export Zero-Parse Binary Payload
    logger.info("--- Stage 8: Zero-Parse Binary Serialization ---")
    scores = df["points"].to_numpy(dtype=np.float32)
    prices = df["price"].to_numpy(dtype=np.float32)

    bytes_written = export_binary_file(
        output_path=output_bin,
        positions=positions,
        scores=scores,
        prices=prices,
        cluster_ids=cluster_ids,
        region_ids=region_ids,
        neighbor_indices=neighbor_indices,
        cluster_count=optimal_k,
    )
    expected_bytes = calculate_file_size(n_records)
    assert bytes_written == expected_bytes, f"Binary size mismatch: {bytes_written} != {expected_bytes}"

    # Stage 9: Export Companion Metadata JSON
    logger.info("--- Stage 9: Companion Metadata JSON Export ---")
    df_meta = df.copy()
    df_meta["cluster_id"] = cluster_ids
    df_meta["region_id"] = region_ids

    meta_dict = build_companion_metadata(
        df=df_meta,
        cluster_profiles=cluster_profiles,
        regions_list=regions_list,
        aroma_tags=aroma_tags,
    )
    meta_bytes = export_companion_metadata_json(
        output_path=output_meta,
        metadata_dict=meta_dict,
    )

    # Stage 10: Self-Validation & Verification
    logger.info("--- Stage 10: Contract Verification & Integrity Checks ---")
    hdr, u_pos, u_scores, u_prices, u_clusters, u_regions, u_twins = load_binary_file(output_bin)
    assert hdr["magic"] == MAGIC_NUMBER, f"Bad magic: {hdr['magic']}"
    assert hdr["version"] == SCHEMA_VERSION, f"Bad version: {hdr['version']}"
    assert hdr["record_count"] == n_records, f"Bad record count: {hdr['record_count']}"
    assert hdr["cluster_count"] == optimal_k, f"Bad cluster count: {hdr['cluster_count']}"
    assert np.max(np.abs(positions - u_pos)) < 1e-6, "Unpacked positions mismatch"
    assert np.array_equal(cluster_ids, u_clusters), "Unpacked cluster IDs mismatch"
    assert np.array_equal(neighbor_indices, u_twins), "Unpacked neighbor indices mismatch"

    meta_loaded = load_companion_metadata_json(output_meta)
    assert meta_loaded["record_count"] == n_records, "Metadata record_count mismatch"
    assert meta_loaded["cluster_count"] == optimal_k, "Metadata cluster_count mismatch"
    assert len(meta_loaded["clusters"]) == optimal_k, "Metadata clusters list mismatch"

    elapsed = time.time() - start_time
    logger.info("=" * 60)
    logger.info("Pipeline Complete in %.2fs!", elapsed)
    logger.info("Binary Buffer: %s (%.2f MB, %d bytes)", output_bin, bytes_written / (1024 * 1024), bytes_written)
    logger.info("Metadata JSON: %s (%.2f MB, %d bytes)", output_meta, meta_bytes / (1024 * 1024), meta_bytes)
    logger.info("=" * 60)

    return {
        "record_count": n_records,
        "cluster_count": optimal_k,
        "region_count": len(regions_list),
        "binary_bytes": bytes_written,
        "metadata_bytes": meta_bytes,
        "elapsed_seconds": elapsed,
    }


# ---------------------------------------------------------------------------
# CLI Argument Parser & Entry Point
# ---------------------------------------------------------------------------

def parse_args(args: Optional[List[str]] = None) -> argparse.Namespace:
    """Parses command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Master CLI for Wine Review 3D WebGL ML Data Pipeline.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--raw-csv",
        type=Path,
        default=RAW_DATA_PATH,
        help="Path to input raw CSV file.",
    )
    parser.add_argument(
        "--output-bin",
        type=Path,
        default=OUTPUT_BIN_PATH,
        help="Path to output .bin binary file.",
    )
    parser.add_argument(
        "--output-meta",
        type=Path,
        default=OUTPUT_META_PATH,
        help="Path to output companion .json metadata file.",
    )
    parser.add_argument(
        "--sample-size",
        type=int,
        default=None,
        help="Number of records to sample for testing (None for full dataset).",
    )
    parser.add_argument(
        "--k-clusters",
        type=int,
        default=None,
        help="Fixed number of macro clusters (skips dynamic evaluation if set).",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Enable fast mode for rapid testing.",
    )
    parser.add_argument(
        "--random-state",
        type=int,
        default=CLUSTERING_RANDOM_STATE,
        help="Random state seed.",
    )
    return parser.parse_args(args)


def main() -> None:
    """CLI Entry point."""
    args = parse_args()
    summary = run_pipeline(
        raw_csv=args.raw_csv,
        output_bin=args.output_bin,
        output_meta=args.output_meta,
        sample_size=args.sample_size,
        k_clusters=args.k_clusters,
        fast=args.fast,
        random_state=args.random_state,
    )
    print(
        f"Pipeline successfully completed {summary['record_count']} records "
        f"in {summary['elapsed_seconds']:.2f}s "
        f"(Binary: {summary['binary_bytes']} bytes, JSON: {summary['metadata_bytes']} bytes)"
    )


if __name__ == "__main__":
    main()
