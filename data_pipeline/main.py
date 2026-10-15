"""
data_pipeline/main.py

Master Pipeline CLI Orchestrator for 3D WebGL Wine Review Data Visualization.
Fulfills Milestone G6-M1 & G6-M2:
- Dual-mode architecture:
  1. Grounded LLM Sensory Distillation (Ollama llama3:8b) with deterministic quote verification
  2. Canonical Reviewer-Neutral Projection & BAAI/bge-small-en-v1.5 dense vector embeddings (384D)
  3. Single-Pass Global Organic Clustering (k in [8, 16]) with composite metric and viability guardrails
  4. Sensory-only Sommelier title synthesis from centroid flavor profiles
  5. Intra-Cluster 3D UMAP micro coordinates bounded within unit sphere ||r|| <= 0.95
  6. PyNNDescent cosine nearest neighbors (N, 5) uint32 with strictly 0 self-loops
  7. Zero-parse 4-byte aligned binary buffer serialization (64 + 44N bytes)
  8. Companion metadata JSON with verified aroma tags and structural attributes
  9. Automated contract self-validation & integrity assertions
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
    PROJECT_ROOT,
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
from data_pipeline.neighbors import compute_sensory_twins
from data_pipeline.umap_model import compute_intra_cluster_umap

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
    use_llm_distill: bool = False,
    distill_engine: str = "ollama",
    ollama_model: str = "llama3:8b",
    ollama_endpoint: str = "http://127.0.0.1:11434",
    distill_cache: Optional[Path] = None,
    distill_workers: int = 4,
    k_clusters: Optional[int] = None,
    fast: bool = False,
    random_state: int = CLUSTERING_RANDOM_STATE,
) -> Dict[str, Any]:
    """
    Executes the end-to-end data pipeline.
    """
    start_time = time.time()
    logger.info("=" * 70)
    logger.info("Starting Wine Review 3D WebGL ML Data Pipeline (Gen 6 Sensory)")
    logger.info("Raw CSV: %s", raw_csv)
    logger.info("Output BIN: %s", output_bin)
    logger.info("Output META: %s", output_meta)
    logger.info("Distillation Mode: %s (engine=%s, model=%s)",
                "LLM Grounded" if use_llm_distill else "Legacy Regex",
                distill_engine, ollama_model)
    if sample_size:
        logger.info("Sample Limit: %d records", sample_size)
    logger.info("=" * 70)

    # -----------------------------------------------------------------------
    # Stage 1: Data Ingestion & Imputation
    # -----------------------------------------------------------------------
    logger.info("--- Stage 1: Data Ingestion & Imputation ---")
    df = load_raw_data(csv_path=raw_csv)
    if sample_size and sample_size < len(df):
        logger.info("Subsampling dataset to %d records...", sample_size)
        df = df.iloc[:sample_size].copy().reset_index(drop=True)
    n_records = len(df)
    logger.info("Loaded and sanitized %d records.", n_records)

    # -----------------------------------------------------------------------
    # Stage 2: Sensory Distillation & Aroma Extraction
    # -----------------------------------------------------------------------
    profiles: Optional[List[Dict[str, Any]]] = None
    aroma_tags: List[List[str]] = []
    canonical_texts: List[str] = []

    if use_llm_distill:
        logger.info("--- Stage 2: Grounded LLM Sensory Distillation (%s via %s) ---", ollama_model, distill_engine)
        from data_pipeline.distill import DistillationCache, batch_distill_reviews
        from data_pipeline.embedding import build_canonical_sensory_string

        cache_path = distill_cache or (PROJECT_ROOT / "data_pipeline" / "cache" / "distill_cache.jsonl")
        cache = DistillationCache(cache_path)
        logger.info("Using distillation cache at %s", cache_path)

        t_distill = time.time()
        raw_reviews = df["description"].fillna("").astype(str).tolist()
        varieties = df["variety"].fillna("Unknown").astype(str).tolist()

        profiles = batch_distill_reviews(
            texts=raw_reviews,
            cache=cache,
            engine=distill_engine,
            model=ollama_model,
            endpoint=ollama_endpoint,
            concurrency=distill_workers,
        )

        for i in range(n_records):
            p = profiles[i]
            aroma_tags.append(p.get("aromas", []))
            canonical_str = build_canonical_sensory_string(varieties[i], p)
            canonical_texts.append(canonical_str)

        total_aromas = sum(len(tags) for tags in aroma_tags)
        wines_with_aromas = sum(1 for tags in aroma_tags if len(tags) > 0)
        logger.info(
            "Distilled %d verified aromas across %d records (%.1f%% coverage) in %.2fs.",
            total_aromas, n_records, (wines_with_aromas / n_records) * 100.0 if n_records > 0 else 0.0,
            time.time() - t_distill
        )
    else:
        logger.info("--- Stage 2: Aroma Wheel Lexicon NLP Filtering (Legacy Fallback) ---")
        from data_pipeline.lexicon import extract_aroma_matrix
        aroma_sp, vocab = extract_aroma_matrix(df["description"])
        vocab_arr = np.array(vocab)
        indptr = aroma_sp.indptr
        indices = aroma_sp.indices

        for i in range(n_records):
            row_indices = indices[indptr[i] : indptr[i + 1]]
            aroma_tags.append(vocab_arr[row_indices].tolist())

        canonical_texts = df["description"].fillna("").astype(str).tolist()
        total_matches = sum(len(tags) for tags in aroma_tags)
        logger.info("Extracted %d aroma tags via legacy regex lexicon.", total_matches)

    # -----------------------------------------------------------------------
    # Stage 3: Dense Semantic Vector Embeddings (384D)
    # -----------------------------------------------------------------------
    logger.info("--- Stage 3: Semantic Dense Vector Embeddings (384D) ---")
    from data_pipeline.embedding import compute_dense_embeddings

    t0 = time.time()
    emb_cache_path = PROJECT_ROOT / "data_pipeline" / "cache" / "bge_embeddings_384d.npy"
    if not sample_size and emb_cache_path.exists():
        logger.info("Found precomputed embeddings cache at %s, loading...", emb_cache_path)
        embeddings = np.load(emb_cache_path)
    else:
        if use_llm_distill:
            embeddings = compute_dense_embeddings(
                texts=canonical_texts,
                embedding_dim=384,
                use_sentence_transformers=True,
                model_name="BAAI/bge-small-en-v1.5",
                random_state=random_state,
            )
        else:
            embeddings = compute_dense_embeddings(
                texts=canonical_texts,
                aroma_matrix=aroma_sp if 'aroma_sp' in locals() else None,
                embedding_dim=384,
                random_state=random_state,
                n_iter=2,
            )
        if not sample_size:
            np.save(emb_cache_path, embeddings)
            logger.info("Saved embeddings cache to %s", emb_cache_path)

    mean_norm = float(np.mean(np.linalg.norm(embeddings, axis=1)))
    logger.info(
        "Generated dense embeddings shape %s (mean L2 norm: %.4f) in %.2fs",
        embeddings.shape, mean_norm, time.time() - t0
    )

    # -----------------------------------------------------------------------
    # Stage 4: Single-Pass Global Organic Clustering (k in [8, 16])
    # -----------------------------------------------------------------------
    logger.info("--- Stage 4: Single-Pass Global Organic Clustering (k in [8, 16]) ---")
    from data_pipeline.clustering import (
        ClusteringConfig,
        evaluate_optimal_k,
        fit_macro_clusters,
        generate_cluster_profiles,
        generate_sensory_cluster_profiles,
        validate_cluster_viability,
    )

    clustering_config = ClusteringConfig(
        k_min=8,
        k_max=16,
        random_state=random_state,
        batch_size=1024 if fast else 4096,
        silhouette_sample_size=min(1000 if fast else 5000, n_records),
    )

    if k_clusters:
        optimal_k = k_clusters
        logger.info("Using user-specified k = %d", optimal_k)
    else:
        optimal_k, metrics_by_k = evaluate_optimal_k(embeddings, config=clustering_config)
        logger.info("Dynamically evaluated optimal k = %d", optimal_k)

    cluster_labels = fit_macro_clusters(embeddings, k=optimal_k, config=clustering_config)
    cluster_ids = cluster_labels.astype(np.uint16)

    # Validate viability guardrails (scale minimum size for subsampled runs)
    min_viable_size = 1000 if n_records >= 10000 else max(5, int(0.01 * n_records))
    validate_cluster_viability(cluster_ids, min_size=min_viable_size, max_share=0.60, raise_violations=False)

    # Generate sensory or legacy cluster profiles
    if use_llm_distill and profiles is not None:
        cluster_profiles = generate_sensory_cluster_profiles(df, cluster_ids, profiles)
    else:
        from data_pipeline.clustering import extract_cluster_aromas
        cluster_aromas = extract_cluster_aromas(df["description"], cluster_labels, top_n=8)
        cluster_profiles = generate_cluster_profiles(df, cluster_labels, cluster_aromas)

    logger.info("Generated %d cluster profiles with sommelier titles.", len(cluster_profiles))

    # -----------------------------------------------------------------------
    # Stage 5: Intra-Cluster 3D Coordinates (Unit Sphere)
    # -----------------------------------------------------------------------
    logger.info("--- Stage 5: Intra-Cluster 3D Coordinates (Unit Sphere) ---")
    t0 = time.time()
    positions = compute_intra_cluster_umap(
        embeddings=embeddings,
        cluster_ids=cluster_ids,
        margin=0.95,
        random_state=random_state,
        n_epochs=50,
        pre_reduce_dim=min(64, n_records - 1) if n_records < 65 else 64,
    )
    radii = np.linalg.norm(positions, axis=1)
    max_radius = float(np.max(radii)) if len(radii) > 0 else 0.0
    logger.info(
        "Computed 3D coordinates in %.2fs. Shape: %s, Max radius: %.4f <= 0.95",
        time.time() - t0, positions.shape, max_radius
    )
    assert max_radius <= 0.950001, f"Radius bounds violation: {max_radius} > 0.95"

    # -----------------------------------------------------------------------
    # Stage 6: Sensory Twins Nearest Neighbor Graph (PyNNDescent)
    # -----------------------------------------------------------------------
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
        K_NEIGHBORS, time.time() - t0, neighbor_indices.shape, neighbor_indices.dtype
    )
    assert neighbor_indices.dtype == np.uint32, f"Neighbor dtype must be uint32, got {neighbor_indices.dtype}"
    assert np.all(neighbor_indices != np.arange(n_records)[:, None]), "Self-loops detected in neighbor graph!"

    # -----------------------------------------------------------------------
    # Stage 7: Region ID Encoding
    # -----------------------------------------------------------------------
    logger.info("--- Stage 7: Region ID Encoding ---")
    region_ids, regions_list, _ = build_region_encoding(df)
    logger.info("Encoded %d unique geographic regions into uint16 IDs.", len(regions_list))

    # -----------------------------------------------------------------------
    # Stage 8: Export Zero-Parse Binary Payload
    # -----------------------------------------------------------------------
    logger.info("--- Stage 8: Zero-Parse Binary Serialization ---")
    scores = df["points"].to_numpy(dtype=np.float32)
    prices = df["price"].to_numpy(dtype=np.float32)

    output_bin.parent.mkdir(parents=True, exist_ok=True)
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

    # -----------------------------------------------------------------------
    # Stage 9: Export Companion Metadata JSON
    # -----------------------------------------------------------------------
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

    # If LLM distillation was used, enrich each wine with its structured palate traits
    if use_llm_distill and profiles is not None:
        for i, wine_entry in enumerate(meta_dict["wines"]):
            if i < len(profiles):
                p = profiles[i]
                wine_entry["structure"] = {
                    "acidity": p.get("acidity", "not_mentioned"),
                    "tannins": p.get("tannins", "not_mentioned"),
                    "body": p.get("body", "not_mentioned"),
                    "oak": p.get("oak", "not_mentioned"),
                }
                wine_entry["palate"] = wine_entry["structure"]
            else:
                wine_entry["structure"] = {
                    "acidity": "not_mentioned",
                    "tannins": "not_mentioned",
                    "body": "not_mentioned",
                    "oak": "not_mentioned",
                }
                wine_entry["palate"] = wine_entry["structure"]

    output_meta.parent.mkdir(parents=True, exist_ok=True)
    meta_bytes = export_companion_metadata_json(
        output_path=output_meta,
        metadata_dict=meta_dict,
    )

    # -----------------------------------------------------------------------
    # Stage 10: Contract Verification & Integrity Checks
    # -----------------------------------------------------------------------
    logger.info("--- Stage 10: Contract Verification & Integrity Checks ---")
    hdr, u_pos, u_scores, u_prices, u_clusters, u_regions, u_twins = load_binary_file(output_bin)
    assert hdr["magic"] == MAGIC_NUMBER, f"Bad magic: {hex(hdr['magic'])}"
    assert hdr["version"] == SCHEMA_VERSION, f"Bad version: {hdr['version']}"
    assert hdr["record_count"] == n_records, f"Bad record count: {hdr['record_count']}"
    assert hdr["cluster_count"] == optimal_k, f"Bad cluster count: {hdr['cluster_count']}"
    assert hdr["offset_positions"] % 4 == 0, "Positions offset misaligned"
    assert hdr["offset_scores"] % 4 == 0, "Scores offset misaligned"
    assert hdr["offset_prices"] % 4 == 0, "Prices offset misaligned"
    assert hdr["offset_clusters"] % 2 == 0, "Clusters offset misaligned"
    assert hdr["offset_regions"] % 2 == 0, "Regions offset misaligned"
    assert hdr["offset_neighbors"] % 4 == 0, "Neighbors offset misaligned"
    assert np.max(np.abs(positions - u_pos)) < 1e-6, "Unpacked positions mismatch"
    assert np.array_equal(cluster_ids, u_clusters), "Unpacked cluster IDs mismatch"
    assert np.array_equal(neighbor_indices, u_twins), "Unpacked neighbor indices mismatch"

    meta_loaded = load_companion_metadata_json(output_meta)
    assert meta_loaded["record_count"] == n_records, "Metadata record_count mismatch"
    assert meta_loaded["cluster_count"] == optimal_k, "Metadata cluster_count mismatch"
    assert len(meta_loaded["clusters"]) == optimal_k, "Metadata clusters list mismatch"

    elapsed = time.time() - start_time
    logger.info("=" * 70)
    logger.info("Pipeline Execution Complete in %.2fs!", elapsed)
    logger.info("Binary Buffer: %s (%.2f MB, %d bytes)", output_bin, bytes_written / (1024 * 1024), bytes_written)
    logger.info("Metadata JSON: %s (%.2f MB, %d bytes)", output_meta, meta_bytes / (1024 * 1024), meta_bytes)
    logger.info("=" * 70)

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
        "--use-llm-distill",
        action="store_true",
        help="Enable Grounded LLM Sensory Distillation with exact quote verification.",
    )
    parser.add_argument(
        "--distill-engine",
        type=str,
        choices=["ollama", "vllm"],
        default="vllm",
        help="LLM distillation execution engine ('vllm' or 'ollama').",
    )
    parser.add_argument(
        "--ollama-model",
        type=str,
        default="Qwen/Qwen2.5-3B-Instruct",
        help="Local LLM model identifier.",
    )
    parser.add_argument(
        "--ollama-endpoint",
        type=str,
        default="http://127.0.0.1:8000",
        help="LLM HTTP API base endpoint URL.",
    )
    parser.add_argument(
        "--distill-cache",
        type=Path,
        default=None,
        help="Path to JSONL distillation cache file (default: data_pipeline/cache/distill_cache.jsonl).",
    )
    parser.add_argument(
        "--distill-workers",
        type=int,
        default=32,
        help="Number of parallel worker threads for LLM API inference.",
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
        use_llm_distill=args.use_llm_distill,
        distill_engine=args.distill_engine,
        ollama_model=args.ollama_model,
        ollama_endpoint=args.ollama_endpoint,
        distill_cache=args.distill_cache,
        distill_workers=args.distill_workers,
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
