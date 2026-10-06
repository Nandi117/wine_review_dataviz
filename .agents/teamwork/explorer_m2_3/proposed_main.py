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
  7. Zero-Parse 4-byte Aligned Binary Buffer Export (data_pipeline.export_bin)
  8. Companion Metadata JSON Lookup Tables (data_pipeline.export_bin)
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
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_distances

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

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("data_pipeline.main")


# ---------------------------------------------------------------------------
# Dynamic Module Integration with Graceful Reference Fallbacks
# ---------------------------------------------------------------------------

def get_dense_embeddings(
    df: pd.DataFrame,
    random_state: int = CLUSTERING_RANDOM_STATE,
    n_components: int = 384,
) -> np.ndarray:
    """
    Computes dense 384-dimensional semantic embeddings.
    Integrates data_pipeline.embedding when available, with fast SVD fallback.
    """
    try:
        from data_pipeline.embedding import compute_dense_embeddings  # type: ignore
        logger.info("Using data_pipeline.embedding.compute_dense_embeddings...")
        return compute_dense_embeddings(df)
    except (ImportError, AttributeError):
        logger.info("Computing dense embeddings via TF-IDF + TruncatedSVD(%d)...", n_components)
        t0 = time.time()
        tfidf = TfidfVectorizer(
            max_features=5000,
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True,
        )
        tfidf_sp = tfidf.fit_transform(df["description"].fillna(""))

        actual_components = min(n_components, tfidf_sp.shape[1] - 1)
        svd = TruncatedSVD(n_components=actual_components, random_state=random_state)
        embeddings = svd.fit_transform(tfidf_sp).astype(np.float32)

        # L2-normalize vectors for cosine consistency
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        embeddings = embeddings / norms

        logger.info("Generated dense embeddings shape %s in %.2fs", embeddings.shape, time.time() - t0)
        return embeddings.astype(np.float32)


def get_intra_cluster_coordinates(
    embeddings: np.ndarray,
    cluster_ids: np.ndarray,
    random_state: int = CLUSTERING_RANDOM_STATE,
    margin: float = 0.95,
) -> np.ndarray:
    """
    Computes 3D micro coordinates normalized within unit sphere ||r|| <= 1.0.
    Integrates data_pipeline.umap_model when available, with PCA/spherical fallback.
    """
    try:
        from data_pipeline.umap_model import compute_intra_cluster_umap, normalize_to_unit_sphere  # type: ignore
        logger.info("Using data_pipeline.umap_model...")
        coords = compute_intra_cluster_umap(embeddings, cluster_ids)
        return normalize_to_unit_sphere(coords, margin=margin)
    except (ImportError, AttributeError):
        logger.info("Computing intra-cluster 3D coordinates via normalized projection...")
        n = len(embeddings)
        coords = np.zeros((n, 3), dtype=np.float32)
        unique_clusters = np.unique(cluster_ids)

        for c in unique_clusters:
            mask = cluster_ids == c
            c_embeddings = embeddings[mask]
            k_c = len(c_embeddings)
            if k_c == 0:
                continue

            if k_c > 3 and c_embeddings.shape[1] >= 3:
                svd = TruncatedSVD(n_components=3, random_state=random_state)
                c_coords = svd.fit_transform(c_embeddings).astype(np.float32)
            else:
                rng = np.random.default_rng(random_state + int(c))
                c_coords = rng.normal(0, 1, size=(k_c, 3)).astype(np.float32)

            # Center around origin
            centered = c_coords - np.mean(c_coords, axis=0, keepdims=True)
            radii = np.linalg.norm(centered, axis=1)
            max_r = np.max(radii) if len(radii) > 0 else 0.0

            if max_r > 0:
                scaled = centered * (margin / max_r)
            else:
                scaled = centered

            coords[mask] = scaled.astype(np.float32)

        # Invariant check: ||r|| <= 1.00001
        radii_all = np.linalg.norm(coords, axis=1)
        assert np.max(radii_all) <= 1.00001, f"Coordinates exceed unit sphere: max radius = {np.max(radii_all)}"
        return coords


def get_sensory_twins(
    embeddings: np.ndarray,
    cluster_ids: np.ndarray,
    k_neighbors: int = K_NEIGHBORS,
) -> np.ndarray:
    """
    Computes top-5 nearest neighbors via Cosine distance.
    Guarantees:
      - Shape: (N, 5)
      - Dtype: uint32
      - Zero self-loops: n_{i,m} != i
      - Distinct indices: |set(n_i)| == 5
    """
    try:
        from data_pipeline.neighbors import compute_sensory_twins  # type: ignore
        logger.info("Using data_pipeline.neighbors.compute_sensory_twins...")
        return compute_sensory_twins(embeddings, k_neighbors=k_neighbors)
    except (ImportError, AttributeError):
        logger.info("Computing sensory twins via batch cosine distance...")
        n = len(embeddings)
        twins = np.zeros((n, k_neighbors), dtype=np.uint32)

        # High-performance cluster-aware / batch search to avoid OOM on 130k
        batch_size = 2000
        for start_idx in range(0, n, batch_size):
            end_idx = min(start_idx + batch_size, n)
            batch = embeddings[start_idx:end_idx]

            # Compute distances from batch to entire dataset
            dists = cosine_distances(batch, embeddings)

            for local_i, global_i in enumerate(range(start_idx, end_idx)):
                # Fill self with infinity to prevent self-loop
                dists[local_i, global_i] = np.inf
                nearest = np.argpartition(dists[local_i], k_neighbors)[:k_neighbors]
                # Sort the top k
                sorted_nearest = nearest[np.argsort(dists[local_i, nearest])]
                twins[global_i] = sorted_nearest.astype(np.uint32)

        return twins


# ---------------------------------------------------------------------------
# Pipeline Execution Engine
# ---------------------------------------------------------------------------

def run_pipeline(
    raw_csv: Path,
    output_bin: Path,
    output_meta: Path,
    sample_size: Optional[int] = None,
    k_clusters: Optional[int] = None,
    fast: bool = False,
    random_state: int = CLUSTERING_RANDOM_STATE,
) -> Dict[str, Any]:
    """
    Executes the end-to-end data pipeline.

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

    # 1. Ingestion
    logger.info("--- Stage 1: Data Ingestion & Imputation ---")
    df = load_raw_data(csv_path=raw_csv)
    if sample_size and sample_size < len(df):
        logger.info("Subsampling dataset to %d records...", sample_size)
        df = df.iloc[:sample_size].copy().reset_index(drop=True)
    n_records = len(df)
    logger.info("Loaded and sanitized %d records.", n_records)

    # 2. Aroma Extraction
    logger.info("--- Stage 2: Aroma Wheel Lexicon NLP Filtering ---")
    aroma_tags = batch_extract_aroma_tags(df["description"])
    total_matches = sum(len(tags) for tags in aroma_tags)
    logger.info("Extracted %d aroma tags across %d records.", total_matches, n_records)

    # 3. Dense Embeddings
    logger.info("--- Stage 3: Semantic Dense Vector Embeddings ---")
    embeddings = get_dense_embeddings(df, random_state=random_state)

    # 4. Dynamic Macro Clustering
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
        metrics_by_k = {}
        logger.info("Using user-specified k = %d", optimal_k)
    else:
        optimal_k, metrics_by_k = evaluate_optimal_k(embeddings, config=clustering_config)
        logger.info("Dynamically evaluated optimal k = %d", optimal_k)

    cluster_labels = fit_macro_clusters(embeddings, k=optimal_k, config=clustering_config)
    cluster_ids = cluster_labels.astype(np.uint16)

    cluster_aromas = extract_cluster_aromas(df["description"], cluster_labels, top_n=8)
    cluster_profiles = generate_cluster_profiles(df, cluster_labels, cluster_aromas)
    logger.info("Generated %d sommelier cluster profiles.", len(cluster_profiles))

    # 5. Intra-Cluster 3D Coordinates
    logger.info("--- Stage 5: Intra-Cluster 3D Coordinates (Unit Sphere) ---")
    positions = get_intra_cluster_coordinates(embeddings, cluster_ids, random_state=random_state)
    logger.info("Computed 3D coordinates. Shape: %s, Max radius: %.4f", positions.shape, np.max(np.linalg.norm(positions, axis=1)))

    # 6. Sensory Twins Nearest Neighbors
    logger.info("--- Stage 6: Sensory Twins Nearest Neighbor Graph ---")
    neighbor_indices = get_sensory_twins(embeddings, cluster_ids, k_neighbors=K_NEIGHBORS)
    logger.info("Computed nearest neighbor graph. Shape: %s, Dtype: %s", neighbor_indices.shape, neighbor_indices.dtype)

    # 7. Region Encoding
    logger.info("--- Stage 7: Region ID Encoding ---")
    region_ids, regions_list, _ = build_region_encoding(df)
    logger.info("Encoded %d unique geographic regions into uint16 IDs.", len(regions_list))

    # 8. Export Binary Payload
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

    # 9. Export Companion Metadata JSON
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

    # 10. Self-Validation & Verification
    logger.info("--- Stage 10: Contract Verification & Integrity Checks ---")
    hdr, u_pos, u_scores, u_prices, u_clusters, u_regions, u_twins = load_binary_file(output_bin)
    assert hdr["magic"] == MAGIC_NUMBER
    assert hdr["version"] == SCHEMA_VERSION
    assert hdr["record_count"] == n_records
    assert hdr["cluster_count"] == optimal_k
    assert np.max(np.abs(positions - u_pos)) < 1e-6
    assert np.array_equal(cluster_ids, u_clusters)
    assert np.array_equal(neighbor_indices, u_twins)

    meta_loaded = load_companion_metadata_json(output_meta)
    assert meta_loaded["record_count"] == n_records
    assert meta_loaded["cluster_count"] == optimal_k
    assert len(meta_loaded["clusters"]) == optimal_k

    elapsed = time.time() - start_time
    logger.info("=" * 60)
    logger.info("Pipeline Complete in %.2fs!", elapsed)
    logger.info("Binary Buffer: %s (%.2f MB)", output_bin, bytes_written / (1024 * 1024))
    logger.info("Metadata JSON: %s (%.2f MB)", output_meta, meta_bytes / (1024 * 1024))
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
    print(f"Pipeline successfully completed {summary['record_count']} records in {summary['elapsed_seconds']:.2f}s")


if __name__ == "__main__":
    main()
