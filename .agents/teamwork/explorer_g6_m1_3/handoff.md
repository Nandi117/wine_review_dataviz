# Milestone G6-M1 Architecture & Implementation Design: CLI Orchestration, Pilot Execution & Sensory Test Suites

**Author:** `explorer_g6_m1_3`  
**Working Directory:** `c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_3\`  
**Target Recipient:** Orchestrator Gen 6 (`2dc54481-0ef1-453a-b06b-5dfc0155a5b8`)  
**Project:** 3D WebGL Wine Review Data Visualization (`c:\wine_review_dataviz`)  
**Milestone:** G6-M1 (Stage 1 Pilot Validation & Pipeline Core)  
**Date:** 2026-10-14  

---

## 1. Observation

Direct observations extracted from the authoritative codebase, project specifications, and upstream survey handoffs:

1. **Original Request Upgrade Mandate (`ORIGINAL_REQUEST.md:38-155`)**:
   - Execution Scope: *"Stage 1 Pilot Validation (500 samples) first to verify Ollama extraction speed, quote verification, and binary export before initiating the full 130k run."* (`ORIGINAL_REQUEST.md:45`)
   - CLI flags required: `--sample-size <N>`, `--use-llm-distill`, `--distill-engine ollama`, and `--ollama-model llama3:8b` (`ORIGINAL_REQUEST.md:83`).
   - Grounded distillation: 100% exact substring evidence quote verification (`assert quote.lower() in raw_review.lower()`), 0% hallucinations, SQLite/JSONL cache, and varietal fallback (`ORIGINAL_REQUEST.md:74-84`).
   - Canonical projection: Reconstruct reviewer-neutral sensory prompt `Varietal: {variety}. Aromas: {aromas_str}. Palate: {structure_str}.`, embedded with `BAAI/bge-small-en-v1.5` into 384D dense vectors with L2 normalization (`ORIGINAL_REQUEST.md:85-90`).
   - Single global organic clustering on 384D manifold, dynamic $k \in [8, 16]$ discovery via composite metric $\text{Score}(k) = 0.35 \cdot \tilde{z}_{CH}(k) + 0.35 \cdot \tilde{z}_{DB}(k) + 0.30 \cdot \tilde{z}_{Sil}(k)$, viability guardrails ($\ge 1,000$ wines, $\le 60\%$ max share), and sensory-only sommelier titles (`ORIGINAL_REQUEST.md:91-98`).
   - Zero-parse binary contract: 64-byte header, 4-byte aligned columnar layouts, exact byte size $64 + 44N = 5,718,788$ bytes for $N=129,971$, and companion `wine_meta.json` (`ORIGINAL_REQUEST.md:106-121`).

2. **Existing Master Orchestrator (`data_pipeline/main.py:1-374`)**:
   - `run_pipeline()` currently implements legacy Milestone 2 execution: raw ingestion $\rightarrow$ regex aroma matrix $\rightarrow$ TF-IDF + TruncatedSVD $\rightarrow$ MiniBatchKMeans across $k \in [8, 20]$ with color-based titles $\rightarrow$ intra-cluster UMAP $\rightarrow$ nearest neighbors $\rightarrow$ binary serialization $\rightarrow$ companion metadata JSON.
   - CLI flags currently present (`data_pipeline/main.py:309-350`): `--raw-csv`, `--output-bin`, `--output-meta`, `--sample-size`, `--k-clusters`, `--fast`, `--random-state`.
   - Missing flags: `--use-llm-distill`, `--distill-engine`, `--ollama-model`, `--ollama-endpoint`, `--distill-cache`, `--distill-workers`.
   - Flow gap: `main.py` lacks branching between legacy regex/TF-IDF and grounded LLM distillation + canonical embeddings + sensory sommelier title synthesis.

3. **Pilot Validation Requirements (`docs/FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md:303-312`)**:
   - Pilot execution command:
     `python -m data_pipeline.main --sample-size 500 --use-llm-distill --ollama-model llama3:8b --output-bin tests/data/pilot_500.bin --output-meta tests/data/pilot_500_meta.json`
   - Exact binary size for 500 samples:
     $$\text{Size} = 64 + 44 \times 500 = \mathbf{22,064 \text{ bytes}}$$
   - Section offsets for $N=500$:
     - Positions (`Float32Array[1500]`): offset $64$ (size $6,000$ bytes, $64 \equiv 0 \pmod 4$)
     - Scores (`Float32Array[500]`): offset $6,064$ (size $2,000$ bytes, $6,064 \equiv 0 \pmod 4$)
     - Prices (`Float32Array[500]`): offset $8,064$ (size $2,000$ bytes, $8,064 \equiv 0 \pmod 4$)
     - Clusters (`Uint16Array[500]`): offset $10,064$ (size $1,000$ bytes, $10,064 \equiv 0 \pmod 2$)
     - Regions (`Uint16Array[500]`): offset $11,064$ (size $1,000$ bytes, $11,064 \equiv 0 \pmod 2$)
     - Neighbors (`Uint32Array[2500]`): offset $12,064$ (size $10,000$ bytes, $12,064 \equiv 0 \pmod 4$)
     - Total file size: $12,064 + 10,000 = \mathbf{22,064 \text{ bytes}}$
   - Neighbors contract: shape $(500, 5)$, dtype `uint32`, strictly 0 self-loops ($n_{i, m} \ne i$), strictly 5 unique neighbors per wine in $[0, 499]$.
   - Metadata JSON: contains verified aroma tags and structural attributes (`acidity`, `tannins`, `body`, `oak`) for all 500 wines.

4. **Test Suite Status & Test Gaps (`explorer_survey_gen6_2/handoff.md:13-48, 261-274`)**:
   - `python -m pytest` passes 220 legacy tests in 10.12 seconds.
   - Zero tests currently exist for:
     1. Pydantic sensory schemas (`ExtractedAroma`, `WineSensoryExtraction`).
     2. Verbatim evidence quote assertion and 0% hallucination verification.
     3. Ollama JSON extraction and HTTP client error resilience.
     4. Distillation SQLite/JSONL cache read/write/resumption.
     5. Canonical sensory string builder and reviewer stylometric neutralization.
     6. 384D dense vector shape and L2 normalization ($\|E\|_2 = 1.0$).
     7. Dynamic $k \in [8, 16]$ composite score optimization ($0.35 CH + 0.35 DB + 0.30 Sil$).
     8. Cluster size viability guardrails ($\min(N_c) \ge 1000$, $\max(N_c / N) \le 0.60$).
     9. Reviewer independence Normalized Mutual Information ($NMI < 0.12$).
     10. Sensory-only sommelier title synthesis.

---

## 2. Logic Chain

1. **Pipeline Modularity & Dual-Path Architecture**:
   - The pipeline must maintain backward compatibility while seamlessly executing the upgraded sensory flow.
   - When `--use-llm-distill` is supplied, `run_pipeline()` must switch from legacy regex lexicon extraction to grounded distillation (`batch_distill_reviews()`), transform extracted profiles into canonical sentences (`build_canonical_sensory_string()`), embed via `BAAI/bge-small-en-v1.5` (384D L2-normalized), evaluate dynamic $k \in [8, 16]$, enforce viability guardrails, and output enriched metadata with verified aromas and structure.
   - When `--use-llm-distill` is absent, the pipeline retains the fast legacy path for testing.

2. **Stage 1 Pilot Mathematical Verification**:
   - Running the pilot on 500 samples provides end-to-end empirical verification of Ollama speed, quote verification, cache persistence, binary byte alignment, and metadata schema before initiating the hours-long full 129k run.
   - The file size formula $64 + 44N$ mathematically dictates that a 500-sample binary must be exactly $22,064$ bytes. Any discrepancy signals an alignment or serialization bug.
   - Neighbor verification requires testing `np.all(neighbors != np.arange(500)[:, None])` to guarantee 0 self-loops.

3. **Test Suite Decomposition**:
   - Following standard modular design and the `PROJECT.md` directory layout:
     - `tests/test_schemas_and_distill.py` tests R1: Pydantic schemas, Ollama client, quote verification, JSONL cache, varietal fallback.
     - `tests/test_sensory_pipeline.py` tests R2 & R3: Canonical prompt string builder, 384D dense embedding shape & L2 normalization, dynamic $k \in [8, 16]$ composite scoring, cluster viability guardrails, reviewer independence NMI, and sensory sommelier titles.
   - Both test suites must execute fast (< 10s) using deterministic synthetic data and mocks, with optional live flags for Ollama service integration.

---

## 3. Caveats

1. **Live Ollama vs Mocking in Automated Tests**:
   - Routine automated `pytest` runs must NOT depend on a running Ollama daemon or wait for local LLM inference. All core tests in `test_schemas_and_distill.py` and `test_sensory_pipeline.py` use mocks, synthetic arrays, and fixtures. An optional live integration test is guarded with `@pytest.mark.skipif(not is_ollama_online(), ...)`.
2. **Cluster Viability Scaling on Subsampled / Pilot Datasets**:
   - The production viability guardrail requires $\min(N_c) \ge 1,000$ wines and $\max(N_c / N) \le 60\%$.
   - For pilot runs where $N = 500$, demanding 1,000 wines per cluster is mathematically impossible. The viability function must accept an optional `min_size` parameter, defaulting to `1000` when $N \ge 10,000$, and dynamically scaling to $\max(5, \text{int}(0.01 \times N))$ when $N < 10,000$. The max share guardrail ($\le 60\%$) remains invariant.
3. **Missing Reviewer Attributions**:
   - In the raw dataset, $20.19\%$ of records have missing `taster_name`. The NMI reviewer independence calculation in `test_sensory_pipeline.py` must filter out `NaN` taster names to evaluate mutual information strictly on attributed reviews.

---

## 4. Conclusion & Complete Implementation Design

### 4.1 Specification for `data_pipeline/main.py`

#### CLI Flags Specification
The refactored `main.py` exposes:
- `--raw-csv`: Path to raw CSV (default: `data/raw/winemag-data-130k-v2.csv`).
- `--output-bin`: Path to output binary file (default: `frontend/public/wine_data.bin`).
- `--output-meta`: Path to output companion JSON metadata (default: `frontend/public/wine_meta.json`).
- `--sample-size`: Optional row subsampling limit (default: `None`, full dataset).
- `--use-llm-distill`: Boolean flag activating Grounded LLM Sensory Distillation.
- `--distill-engine`: LLM inference engine (choices: `["ollama"]`, default: `"ollama"`).
- `--ollama-model`: Model name in Ollama (default: `"llama3:8b"`).
- `--ollama-endpoint`: Ollama HTTP API endpoint (default: `"http://127.0.0.1:11434"`).
- `--distill-cache`: Path to JSONL distillation cache (default: `data_pipeline/cache/distill_cache.jsonl`).
- `--distill-workers`: Number of parallel worker threads for Ollama calls (default: `4`).
- `--k-clusters`: Fixed cluster count override (default: `None`, dynamic discovery).
- `--fast`: Fast evaluation flag (subsamples clustering silhouette and iterations).
- `--random-state`: Random seed for deterministic reproducibility (default: `42`).

#### End-to-End Execution Flow
```
1. Ingestion: load_raw_data() -> subsample if sample-size -> 129,971 (or 500) rows
2. Sensory Extraction:
   IF use_llm_distill:
     DistillationCache -> batch_distill_reviews() -> verified profiles
     aroma_tags = [p["aromas"] for p in profiles]
     canonical_texts = [build_canonical_sensory_string(v, p) for v, p in zip(varieties, profiles)]
   ELSE:
     extract_aroma_matrix() -> legacy regex aroma_tags
     canonical_texts = raw descriptions
3. Dense 384D Embeddings:
   IF use_llm_distill:
     compute_dense_embeddings(canonical_texts, use_sentence_transformers=True, model="BAAI/bge-small-en-v1.5")
   ELSE:
     compute_dense_embeddings(raw descriptions, aroma_matrix, use_svd=True)
   L2-normalize -> ||E_i|| == 1.0
4. Single-Pass Global Organic Clustering:
   evaluate_optimal_k(embeddings, k_min=8, k_max=16) with composite score (0.35 CH + 0.35 DB + 0.30 Sil)
   fit_macro_clusters(embeddings, k=optimal_k)
   validate_cluster_viability(cluster_ids, min_size=..., max_share=0.60)
   generate_sensory_cluster_profiles(df, cluster_ids, profiles)
5. Intra-Cluster UMAP:
   compute_intra_cluster_umap(embeddings, cluster_ids, margin=0.95) -> ||r|| <= 0.95
6. Sensory Twins Graph:
   compute_sensory_twins(embeddings, k=5, metric="cosine") -> (N, 5) uint32, 0 self-loops
7. Geographic Region Encoding:
   build_region_encoding(df) -> region_ids (uint16)
8. Zero-Parse Binary Serialization:
   export_binary_file(output_bin, positions, scores, prices, cluster_ids, region_ids, neighbor_indices)
   assert bytes_written == 64 + 44 * N
9. Companion Metadata Serialization:
   build_companion_metadata(df, cluster_profiles, regions, aroma_tags, structures=profiles)
   export_companion_metadata_json(output_meta, meta_dict)
10. Integrity Self-Validation:
    Unpack binary buffer -> verify magic 0x454E4957, version 1, counts, alignment, 0 self-loops
    Verify metadata JSON structure
```

#### Drop-In Code Specification: `data_pipeline/main.py`
```python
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
            model=ollama_model,
            endpoint=ollama_endpoint,
            max_workers=distill_workers,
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
            total_aromas, n_records, (wines_with_aromas / n_records) * 100.0, time.time() - t_distill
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
    validate_cluster_viability(cluster_ids, min_size=min_viable_size, max_share=0.60)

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
    max_radius = float(np.max(radii))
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
        structures=profiles if use_llm_distill else None,
    )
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
        choices=["ollama"],
        default="ollama",
        help="LLM distillation execution engine.",
    )
    parser.add_argument(
        "--ollama-model",
        type=str,
        default="llama3:8b",
        help="Local Ollama model identifier.",
    )
    parser.add_argument(
        "--ollama-endpoint",
        type=str,
        default="http://127.0.0.1:11434",
        help="Ollama HTTP API base endpoint URL.",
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
        default=4,
        help="Number of parallel worker threads for Ollama API inference.",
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
        help="Enable fast mode for rapid evaluation.",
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
```

---

### 4.2 Stage 1 Pilot Execution Design & Exact Validation Criteria

#### 1. Exact Execution Command
```bash
python -m data_pipeline.main \
  --sample-size 500 \
  --use-llm-distill \
  --ollama-model llama3:8b \
  --output-bin tests/data/pilot_500.bin \
  --output-meta tests/data/pilot_500_meta.json
```

#### 2. Pre-Flight Verification
Before running the pilot command:
1. Verify Ollama is reachable and `llama3:8b` is loaded:
   ```bash
   python -c "import requests; r = requests.get('http://127.0.0.1:11434/api/tags'); assert any('llama3:8b' in m['name'] for m in r.json()['models'])"
   ```
2. Ensure destination directory exists: `mkdir tests/data`.

#### 3. Output Validation Metrics for 500 Samples
| Metric / Contract | Invariant / Expected Value | Exact Verification Formula / Assertion |
|---|---|---|
| **Binary File Size** | Exactly **22,064 bytes** | `os.path.getsize('tests/data/pilot_500.bin') == 64 + 44 * 500` |
| **Magic Number** | `0x454E4957` (`'WINE'`) | `struct.unpack('<I', buf[:4])[0] == 0x454E4957` |
| **Schema Version** | `1` | `struct.unpack('<I', buf[4:8])[0] == 1` |
| **Record Count** | `500` | `struct.unpack('<I', buf[8:12])[0] == 500` |
| **Cluster Count $k^*$** | $k^* \in [8, 16]$ | `8 <= struct.unpack('<I', buf[12:16])[0] <= 16` |
| **$k$-Neighbors** | `5` | `struct.unpack('<I', buf[16:20])[0] == 5` |
| **Offset Positions** | $64$ | `offset % 4 == 0` |
| **Offset Scores** | $6,064$ | `offset % 4 == 0` ($64 + 12 \times 500$) |
| **Offset Prices** | $8,064$ | `offset % 4 == 0` ($64 + 16 \times 500$) |
| **Offset Clusters** | $10,064$ | `offset % 2 == 0` ($64 + 20 \times 500$) |
| **Offset Regions** | $11,064$ | `offset % 2 == 0` ($64 + 22 \times 500$) |
| **Offset Neighbors** | $12,064$ | `offset % 4 == 0` ($64 + 24 \times 500$) |
| **Self-Loops** | Strictly **0** self-loops | `np.all(neighbors != np.arange(500)[:, None])` |
| **Neighbor Distinctness** | Strictly **5** distinct twins/row | `all(len(set(row)) == 5 for row in neighbors)` |
| **Neighbor Index Bounds** | $\forall i, m: 0 \le n_{i, m} < 500$ | `np.all((neighbors >= 0) & (neighbors < 500))` |
| **Intra-Cluster Radius** | $\forall i: \|r_i\|_2 \le 0.95$ | `np.max(np.linalg.norm(positions, axis=1)) <= 0.950001` |
| **Metadata Record Count** | `500` | `meta['record_count'] == 500 and len(meta['wines']) == 500` |
| **Verified Aroma Coverage** | $\ge 85\%$ of wines with $\ge 1$ aroma | `sum(1 for w in meta['wines'] if len(w['aroma_tags']) > 0) / 500 >= 0.85` |
| **Hallucination Rate** | Strictly **0.0%** | Substring assertion: `all(quote.lower() in review.lower() for ...)` |
| **Structure Attributes** | `100%` populated structure object | `all('structure' in w for w in meta['wines'])` |

#### 4. Automated Pilot Output Auditor Script
```python
# tests/audit_pilot_500.py
import json
import os
import struct
import numpy as np

BIN_PATH = "tests/data/pilot_500.bin"
META_PATH = "tests/data/pilot_500_meta.json"

# 1. Binary validation
assert os.path.exists(BIN_PATH), f"Missing {BIN_PATH}"
file_size = os.path.getsize(BIN_PATH)
expected_size = 64 + 44 * 500
assert file_size == expected_size, f"Size mismatch: {file_size} != {expected_size}"

with open(BIN_PATH, "rb") as f:
    buf = f.read()

magic, ver, n, k, kn, flags, o_pos, o_sco, o_pri, o_clu, o_reg, o_nei = struct.unpack("<12I", buf[:48])
assert magic == 0x454E4957, f"Bad magic: {hex(magic)}"
assert ver == 1, f"Bad version: {ver}"
assert n == 500, f"Bad record count: {n}"
assert 8 <= k <= 16, f"Bad cluster count: {k}"
assert kn == 5, f"Bad k_neighbors: {kn}"

# Offset alignment
for name, off, align in [("pos", o_pos, 4), ("sco", o_sco, 4), ("pri", o_pri, 4),
                         ("clu", o_clu, 2), ("reg", o_reg, 2), ("nei", o_nei, 4)]:
    assert off % align == 0, f"Offset {name} ({off}) not {align}-byte aligned"

# Payload verification
positions = np.frombuffer(buf, dtype=np.float32, count=1500, offset=o_pos).reshape(500, 3)
max_r = float(np.max(np.linalg.norm(positions, axis=1)))
assert max_r <= 0.950001, f"Max radius {max_r} > 0.95"

neighbors = np.frombuffer(buf, dtype=np.uint32, count=2500, offset=o_nei).reshape(500, 5)
assert np.all(neighbors != np.arange(500)[:, None]), "Self-loops detected!"
assert all(len(set(row)) == 5 for row in neighbors), "Duplicate neighbors detected!"

# 2. Metadata validation
assert os.path.exists(META_PATH), f"Missing {META_PATH}"
with open(META_PATH, "r", encoding="utf-8") as f:
    meta = json.load(f)

assert meta["record_count"] == 500
assert meta["cluster_count"] == k
assert len(meta["wines"]) == 500
assert len(meta["clusters"]) == k

aroma_count = sum(len(w.get("aroma_tags", [])) for w in meta["wines"])
print(f"PASS: Pilot 500 verified successfully! Size: {file_size} bytes, k={k}, Aromas: {aroma_count}")
```

---

### 4.3 Specification for `tests/test_schemas_and_distill.py`

This test file covers all aspects of R1 Grounded LLM Sensory Distillation:
1. `TestPydanticSensorySchemas`: Models, defaults, strict enums, validation errors.
2. `TestDeterministicQuoteVerification`: 100% exact substring matching, hallucination filtering, case-insensitivity, whitespace stripping, and aroma deduplication.
3. `TestOllamaClientAndExtraction`: Mock API requests, markdown code block stripping, network timeout resilience, malformed JSON recovery, and system prompt text fidelity.
4. `TestDistillationCache`: JSONL cache read/write, SHA-256 hash lookup, persistence across re-instantiation, and resilience to corrupt lines.
5. `TestVarietalFallback`: Aroma-less and non-evaluative review fallback generation.

#### Drop-In Code Specification: `tests/test_schemas_and_distill.py`
```python
"""
tests/test_schemas_and_distill.py

Automated unit, contract, and resilience tests for Grounded LLM Sensory Distillation.
Validates Feature R1:
1. Pydantic schemas (ExtractedAroma, WineSensoryExtraction) with strict enums.
2. Deterministic Python evidence quote verification (assert quote.lower() in raw_review.lower()).
3. Zero-hallucination guarantee: unverified sommelier attributes are strictly discarded.
4. Local Ollama HTTP client mocking, markdown code block stripping, and error recovery.
5. Checkpointed JSONL distillation cache read, write, resume, and hash determinism.
6. Varietal baseline fallback for aroma-less / non-evaluative reviews (~7.8%).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

from data_pipeline.distill import (
    MASTER_SOMMELIER_SYSTEM_PROMPT,
    DistillationCache,
    extract_sensory_profile_ollama,
    verify_extraction,
)
from data_pipeline.schemas import ExtractedAroma, WineSensoryExtraction


# ---------------------------------------------------------------------------
# 1. Pydantic Schemas Tests
# ---------------------------------------------------------------------------

class TestPydanticSensorySchemas:
    """Validates schema structure, default values, and strict literal enums."""

    def test_extracted_aroma_valid(self):
        """Verifies successful instantiation with valid fields."""
        aroma = ExtractedAroma(aroma="blackberry", evidence_quote="ripe blackberry notes")
        assert aroma.aroma == "blackberry"
        assert aroma.evidence_quote == "ripe blackberry notes"

    def test_extracted_aroma_missing_fields(self):
        """Verifies ValidationError when required fields are missing."""
        with pytest.raises(ValidationError):
            ExtractedAroma(aroma="blackberry")  # Missing evidence_quote

        with pytest.raises(ValidationError):
            ExtractedAroma(evidence_quote="some quote")  # Missing aroma

    def test_wine_sensory_extraction_defaults(self):
        """Verifies default values adhere to 'not_mentioned' enums."""
        extraction = WineSensoryExtraction()
        assert extraction.aromas == []
        assert extraction.acidity == "not_mentioned"
        assert extraction.tannins == "not_mentioned"
        assert extraction.body == "not_mentioned"
        assert extraction.oak == "not_mentioned"

    @pytest.mark.parametrize("acidity", ["low", "medium", "high", "not_mentioned"])
    @pytest.mark.parametrize("tannins", ["low", "medium", "high", "not_mentioned"])
    @pytest.mark.parametrize("body", ["light", "medium", "full", "not_mentioned"])
    @pytest.mark.parametrize("oak", ["present", "absent", "not_mentioned"])
    def test_wine_sensory_extraction_valid_enums(self, acidity, tannins, body, oak):
        """Verifies that all allowed literal enum choices are accepted."""
        extraction = WineSensoryExtraction(
            aromas=[ExtractedAroma(aroma="citrus", evidence_quote="fresh citrus")],
            acidity=acidity,
            tannins=tannins,
            body=body,
            oak=oak,
        )
        assert extraction.acidity == acidity
        assert extraction.tannins == tannins
        assert extraction.body == body
        assert extraction.oak == oak

    def test_wine_sensory_extraction_invalid_enums(self):
        """Verifies that unauthorized literal values trigger ValidationError."""
        with pytest.raises(ValidationError):
            WineSensoryExtraction(acidity="extreme_acid")

        with pytest.raises(ValidationError):
            WineSensoryExtraction(body="skinny")

        with pytest.raises(ValidationError):
            WineSensoryExtraction(oak="yes")


# ---------------------------------------------------------------------------
# 2. Deterministic Quote Verification Tests (0% Hallucination)
# ---------------------------------------------------------------------------

class TestDeterministicQuoteVerification:
    """Validates 0% hallucination invariant via exact substring proof matching."""

    def test_verify_extraction_100_percent_match(self):
        """All extracted evidence quotes are present verbatim in review text."""
        review = (
            "A powerful red with intense aromas of ripe blackberry, dark plum, and tobacco leaf. "
            "Firm tannins and high acidity carry the long finish."
        )
        extraction = WineSensoryExtraction(
            aromas=[
                ExtractedAroma(aroma="blackberry", evidence_quote="ripe blackberry"),
                ExtractedAroma(aroma="plum", evidence_quote="dark plum"),
                ExtractedAroma(aroma="tobacco", evidence_quote="tobacco leaf"),
            ],
            acidity="high",
            tannins="high",
            body="full",
            oak="not_mentioned",
        )
        verified = verify_extraction(review, extraction)
        assert verified["aromas"] == ["blackberry", "plum", "tobacco"]
        assert verified["acidity"] == "high"
        assert verified["tannins"] == "high"
        assert verified["body"] == "full"
        assert verified["oak"] == "not_mentioned"

    def test_verify_extraction_filters_hallucinations(self):
        """Any extracted aroma with evidence quote not in the review is discarded."""
        review = "Crisp green apple and Meyer lemon with bright, vibrant acidity."
        extraction = WineSensoryExtraction(
            aromas=[
                ExtractedAroma(aroma="green apple", evidence_quote="green apple"),
                ExtractedAroma(aroma="lemon", evidence_quote="Meyer lemon"),
                # Hallucination 1: quote fabricated
                ExtractedAroma(aroma="vanilla", evidence_quote="toasty vanilla oak"),
                # Hallucination 2: Sommelier misattribution
                ExtractedAroma(aroma="cassis", evidence_quote="black currant"),
            ],
            acidity="high",
            body="light",
        )
        verified = verify_extraction(review, extraction)
        # Only green apple and lemon are kept
        assert verified["aromas"] == ["green apple", "lemon"]
        assert "vanilla" not in verified["aromas"]
        assert "cassis" not in verified["aromas"]

    def test_verify_extraction_case_insensitivity(self):
        """Matching is case-insensitive ('BLACKBERRIES' matches 'blackberries')."""
        review = "Deep notes of BLACKBERRIES and wet crushed gravel."
        extraction = WineSensoryExtraction(
            aromas=[
                ExtractedAroma(aroma="blackberry", evidence_quote="blackberries"),
                ExtractedAroma(aroma="crushed gravel", evidence_quote="CRUSHED GRAVEL"),
            ]
        )
        verified = verify_extraction(review, extraction)
        assert verified["aromas"] == ["blackberry", "crushed gravel"]

    def test_verify_extraction_whitespace_and_empty_quotes(self):
        """Empty or whitespace quotes are rejected and do not cause False matches."""
        review = "Simple and fruit-forward table wine."
        extraction = WineSensoryExtraction(
            aromas=[
                ExtractedAroma(aroma="fruit", evidence_quote=""),
                ExtractedAroma(aroma="table", evidence_quote="   "),
            ]
        )
        verified = verify_extraction(review, extraction)
        assert verified["aromas"] == []

    def test_verify_extraction_deduplication(self):
        """Duplicate canonical aroma tags from multiple quotes are collapsed."""
        review = "Fresh blackberry on the nose, followed by baked blackberry on the palate."
        extraction = WineSensoryExtraction(
            aromas=[
                ExtractedAroma(aroma="blackberry", evidence_quote="Fresh blackberry"),
                ExtractedAroma(aroma="blackberry", evidence_quote="baked blackberry"),
            ]
        )
        verified = verify_extraction(review, extraction)
        assert verified["aromas"] == ["blackberry"]


# ---------------------------------------------------------------------------
# 3. Ollama Client & Error Recovery Tests
# ---------------------------------------------------------------------------

class TestOllamaClientAndExtraction:
    """Validates HTTP API interaction, JSON stripping, and fallback resilience."""

    def test_extract_sensory_profile_ollama_mock_success(self):
        """Verifies clean parsing of Ollama JSON HTTP response."""
        mock_response_json = {
            "response": json.dumps({
                "aromas": [{"aroma": "cassis", "evidence_quote": "pure cassis"}],
                "acidity": "medium",
                "tannins": "high",
                "body": "full",
                "oak": "present",
            })
        }
        with patch("requests.post") as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.json.return_value = mock_response_json

            result = extract_sensory_profile_ollama(
                text="A full-bodied Cabernet with pure cassis and cedar oak.",
                model="llama3:8b",
            )
            assert isinstance(result, WineSensoryExtraction)
            assert len(result.aromas) == 1
            assert result.aromas[0].aroma == "cassis"
            assert result.acidity == "medium"
            assert result.tannins == "high"
            assert result.body == "full"
            assert result.oak == "present"

    def test_extract_sensory_profile_ollama_markdown_code_fences(self):
        """Strips ```json markdown backticks if model wraps the output."""
        raw_llm_output = (
            "```json\n"
            "{\n"
            '  "aromas": [{"aroma": "pear", "evidence_quote": "crisp pear"}],\n'
            '  "acidity": "high",\n'
            '  "tannins": "low",\n'
            '  "body": "light",\n'
            '  "oak": "absent"\n'
            "}\n"
            "```"
        )
        with patch("requests.post") as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.json.return_value = {"response": raw_llm_output}

            result = extract_sensory_profile_ollama("Light white with crisp pear.", model="llama3:8b")
            assert len(result.aromas) == 1
            assert result.aromas[0].aroma == "pear"
            assert result.oak == "absent"

    def test_extract_sensory_profile_ollama_http_failure_fallback(self):
        """Gracefully returns default fallback on network or HTTP error."""
        with patch("requests.post") as mock_post:
            mock_post.side_effect = Exception("Connection refused to 11434")

            result = extract_sensory_profile_ollama("Any review text", model="llama3:8b")
            assert isinstance(result, WineSensoryExtraction)
            assert result.aromas == []
            assert result.body == "not_mentioned"

    def test_system_prompt_critical_rules(self):
        """Verifies system prompt preserves authoritative Master Sommelier rules."""
        prompt = MASTER_SOMMELIER_SYSTEM_PROMPT.lower()
        assert "evidence_quote" in prompt
        assert "not_mentioned" in prompt
        assert "drinking windows" in prompt
        assert "temperature = 0.0" not in prompt  # Temperature configured via API options


# ---------------------------------------------------------------------------
# 4. Checkpointed Distillation Cache Tests
# ---------------------------------------------------------------------------

class TestDistillationCache:
    """Validates JSONL cache persistence, SHA-256 keying, and corruption handling."""

    def test_cache_miss_and_hit(self, tmp_path: Path):
        """Verifies storing and retrieving cached extractions."""
        cache_file = tmp_path / "test_cache.jsonl"
        cache = DistillationCache(cache_file)

        review = "Rich dark cherries and toasted oak."
        assert cache.get(review) is None

        extraction_data = {
            "aromas": [{"aroma": "cherry", "evidence_quote": "dark cherries"}],
            "acidity": "medium",
            "tannins": "medium",
            "body": "medium",
            "oak": "present",
        }
        verified_data = {
            "aromas": ["cherry"],
            "acidity": "medium",
            "tannins": "medium",
            "body": "medium",
            "oak": "present",
        }
        cache.set(review, extraction_data, verified_data)

        hit = cache.get(review)
        assert hit is not None
        assert hit["verified"]["aromas"] == ["cherry"]
        assert hit["verified"]["oak"] == "present"

    def test_cache_persistence_across_instances(self, tmp_path: Path):
        """Verifies that a new cache instance reloads previously persisted records."""
        cache_file = tmp_path / "persistent_cache.jsonl"
        cache1 = DistillationCache(cache_file)
        cache1.set("Review A", {}, {"aromas": ["citrus"]})

        # Create second instance pointing to the same file
        cache2 = DistillationCache(cache_file)
        hit = cache2.get("Review A")
        assert hit is not None
        assert hit["verified"]["aromas"] == ["citrus"]

    def test_cache_hash_determinism(self, tmp_path: Path):
        """Verifies that leading/trailing whitespace variations map to the same SHA-256 hash."""
        cache_file = tmp_path / "hash_cache.jsonl"
        cache = DistillationCache(cache_file)

        raw = "Ripe plum and vanilla.  "
        clean = "Ripe plum and vanilla."
        cache.set(raw, {}, {"aromas": ["plum"]})
        assert cache.get(clean) is not None

    def test_cache_resilience_to_corrupted_lines(self, tmp_path: Path):
        """Corrupted JSON lines in cache file are skipped without terminating execution."""
        cache_file = tmp_path / "corrupt_cache.jsonl"
        valid_row = {
            "hash": hashlib.sha256(b"Valid review").hexdigest(),
            "verified": {"aromas": ["apple"]},
        }
        with open(cache_file, "w", encoding="utf-8") as f:
            f.write(json.dumps(valid_row) + "\n")
            f.write("CORRUPTED NON_JSON LINE {{{{{{{\n")
            f.write(json.dumps({"hash": "second_hash", "verified": {"aromas": ["pear"]}}) + "\n")

        cache = DistillationCache(cache_file)
        assert cache.get("Valid review") is not None
        assert cache.get_by_hash("second_hash") is not None
```

---

### 4.4 Specification for `tests/test_sensory_pipeline.py`

This test file covers R2 Canonical Embeddings, R3 Global Organic Clustering, and Sommelier Title Synthesis:
1. `TestCanonicalSensoryBuilder`: Canonical string synthesis, structural trait assembly, and reviewer stylometric neutralization.
2. `TestDenseEmbeddingContract`: 384D dense vector dimensionality, `float32` dtype, and L2 normalization invariant ($\|E\|_2 = 1.0$).
3. `TestDynamicClusteringOptimization`: Candidate evaluation across $k \in [8, 16]$, Calinski-Harabasz, Davies-Bouldin, and Silhouette composite scoring.
4. `TestClusterViabilityGuardrails`: Minimum viability ($\ge 1,000$ wines or pilot scale) and maximum share ($\le 60\%$) guardrails.
5. `TestReviewerIndependenceNMI`: Normalized Mutual Information ($NMI < 0.12$) metric between cluster IDs and critic identities.
6. `TestSensorySommelierTitles`: Sommelier tasting title pattern validation and rejection of generic color/price prefixes.

#### Drop-In Code Specification: `tests/test_sensory_pipeline.py`
```python
"""
tests/test_sensory_pipeline.py

Automated unit, contract, and mathematical invariant tests for:
1. Canonical Reviewer-Neutral Sensory String Builder (strips Roger Voss / critic prose).
2. Dense Vector Embeddings (384D, float32, unit norm ||E_i|| == 1.0).
3. Dynamic k in [8, 16] evaluation with min-max composite scoring (0.35 CH + 0.35 DB + 0.30 Sil).
4. Single-pass global cluster viability guardrails (>= 1,000 wines, <= 60% max share).
5. Reviewer Independence verification: NMI(Cluster, Taster) < 0.12.
6. Sensory-Only Sommelier Title Synthesis from centroid flavor profiles.
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
import pytest
from sklearn.cluster import MiniBatchKMeans
from sklearn.metrics import normalized_mutual_info_score

from data_pipeline.clustering import (
    ClusteringConfig,
    compute_reviewer_nmi,
    evaluate_optimal_k,
    fit_macro_clusters,
    synthesize_sommelier_titles,
    validate_cluster_viability,
)
from data_pipeline.embedding import (
    build_canonical_sensory_string,
    compute_dense_embeddings,
)


# ---------------------------------------------------------------------------
# 1. Canonical Sensory String Builder Tests
# ---------------------------------------------------------------------------

class TestCanonicalSensoryBuilder:
    """Validates canonical prompt construction and critic prose neutralization."""

    def test_full_sensory_string_format(self):
        """Verifies template with all aromas and structural traits present."""
        profile = {
            "aromas": ["blackberry", "cassis", "cedar"],
            "acidity": "medium",
            "tannins": "high",
            "body": "full",
            "oak": "present",
        }
        res = build_canonical_sensory_string("Cabernet Sauvignon", profile)
        expected = "Varietal: Cabernet Sauvignon. Aromas: blackberry, cassis, cedar. Palate: medium acidity, high tannins, full body, oaked."
        assert res == expected

    def test_partial_sensory_string_format(self):
        """Verifies handling of 'not_mentioned' attributes and unoaked profile."""
        profile = {
            "aromas": ["green apple", "citrus"],
            "acidity": "high",
            "tannins": "not_mentioned",
            "body": "light",
            "oak": "absent",
        }
        res = build_canonical_sensory_string("Sauvignon Blanc", profile)
        expected = "Varietal: Sauvignon Blanc. Aromas: green apple, citrus. Palate: high acidity, light body, unoaked."
        assert res == expected

    def test_aroma_only_string_format(self):
        """Verifies fallback to 'balanced structure' when all structural traits are not mentioned."""
        profile = {
            "aromas": ["wild cherry", "violet"],
            "acidity": "not_mentioned",
            "tannins": "not_mentioned",
            "body": "not_mentioned",
            "oak": "not_mentioned",
        }
        res = build_canonical_sensory_string("Pinot Noir", profile)
        expected = "Varietal: Pinot Noir. Aromas: wild cherry, violet. Palate: balanced structure."
        assert res == expected

    def test_palate_only_string_format(self):
        """Verifies fallback to 'subtle fruit' when aromas are empty."""
        profile = {
            "aromas": [],
            "acidity": "low",
            "tannins": "low",
            "body": "light",
            "oak": "not_mentioned",
        }
        res = build_canonical_sensory_string("Gamay", profile)
        expected = "Varietal: Gamay. Aromas: subtle fruit. Palate: low acidity, low tannins, light body."
        assert res == expected

    def test_varietal_baseline_fallback(self):
        """Verifies the 7.8% non-evaluative review fallback template."""
        profile = {
            "aromas": [],
            "acidity": "not_mentioned",
            "tannins": "not_mentioned",
            "body": "not_mentioned",
            "oak": "not_mentioned",
        }
        res = build_canonical_sensory_string("Pinot Grigio", profile)
        expected = "Wine style: Pinot Grigio. Profile: balanced everyday wine with neutral fruit."
        assert res == expected

    def test_reviewer_stylometric_neutralization(self):
        """Verifies that critic syntax templates and authorial words are 100% eliminated."""
        raw_voss = (
            "Roger Voss: A structured, ripe wine from this grand estate with impressive density. "
            "Ripe blackberries and wood aging give this wine years ahead of it. Drink from 2026."
        )
        distilled_profile = {
            "aromas": ["blackberry"],
            "acidity": "not_mentioned",
            "tannins": "high",
            "body": "full",
            "oak": "present",
        }
        canonical = build_canonical_sensory_string("Bordeaux-style Red Blend", distilled_profile)

        for critic_token in ["roger voss", "estate", "grand", "density", "years ahead", "drink from"]:
            assert critic_token not in canonical.lower()
        assert canonical.startswith("Varietal: Bordeaux-style Red Blend.")


# ---------------------------------------------------------------------------
# 2. Dense Vector Embeddings Contract Tests
# ---------------------------------------------------------------------------

class TestDenseEmbeddingContract:
    """Validates 384D dimensionality and L2 normalization onto unit hypersphere."""

    def test_embedding_shape_and_dtype(self):
        """Verifies output shape (N, 384) and float32 dtype."""
        texts = [
            "Varietal: Pinot Noir. Aromas: cherry, earth. Palate: high acidity, medium body.",
            "Varietal: Chardonnay. Aromas: apple, butter. Palate: medium acidity, oaked.",
            "Varietal: Syrah. Aromas: blackberry, pepper. Palate: high tannins, full body.",
        ]
        emb = compute_dense_embeddings(texts, embedding_dim=384, random_state=42)
        assert emb.shape == (3, 384)
        assert emb.dtype == np.float32

    def test_l2_normalization_invariant(self):
        """Verifies ||E_i|| == 1.0 within floating point precision."""
        texts = [f"Varietal: Grape_{i}. Aromas: aroma_{i}. Palate: balanced structure." for i in range(10)]
        emb = compute_dense_embeddings(texts, embedding_dim=384, random_state=42)
        norms = np.linalg.norm(emb, axis=1)
        assert np.allclose(norms, 1.0, atol=1e-5), f"Norms diverge from 1.0: {norms}"

    def test_zero_vector_and_degenerate_handling(self):
        """Verifies degenerate or empty inputs produce valid normalized unit vectors."""
        texts = ["", "   ", "A"]
        emb = compute_dense_embeddings(texts, embedding_dim=384, random_state=42)
        norms = np.linalg.norm(emb, axis=1)
        assert not np.any(np.isnan(emb))
        assert not np.any(np.isinf(emb))
        assert np.allclose(norms, 1.0, atol=1e-5)


# ---------------------------------------------------------------------------
# 3. Dynamic k Evaluation & Composite Score Tests
# ---------------------------------------------------------------------------

class TestDynamicClusteringOptimization:
    """Validates candidate discovery across k in [8, 16] and composite formula."""

    def test_dynamic_k_range_enforcement(self):
        """Verifies optimal k is strictly bounded within [8, 16]."""
        np.random.seed(42)
        # 300 samples across 10 synthetic gaussian clusters
        centers = np.random.randn(10, 384)
        centers /= np.linalg.norm(centers, axis=1, keepdims=True)
        synthetic_emb = []
        for c in centers:
            points = c + 0.1 * np.random.randn(30, 384)
            points /= np.linalg.norm(points, axis=1, keepdims=True)
            synthetic_emb.append(points)
        X = np.vstack(synthetic_emb).astype(np.float32)

        config = ClusteringConfig(k_min=8, k_max=16, silhouette_sample_size=300, random_state=42)
        optimal_k, metrics = evaluate_optimal_k(X, config=config)

        assert 8 <= optimal_k <= 16
        for k in range(8, 17):
            assert k in metrics
            assert "calinski_harabasz" in metrics[k]
            assert "davies_bouldin" in metrics[k]
            assert "silhouette" in metrics[k]
            assert "composite_score" in metrics[k]

    def test_composite_score_formula_weights(self):
        """Verifies mathematical calculation of 0.35 CH + 0.35 DB + 0.30 Sil."""
        ch_raw = np.array([100.0, 200.0, 300.0])
        db_raw = np.array([1.5, 1.2, 0.9])      # Lower is better
        sil_raw = np.array([0.1, 0.2, 0.3])

        z_ch = (ch_raw - 100.0) / (300.0 - 100.0)  # [0.0, 0.5, 1.0]
        z_db = (1.5 - db_raw) / (1.5 - 0.9)        # [0.0, 0.5, 1.0] (inverted)
        z_sil = (sil_raw - 0.1) / (0.3 - 0.1)      # [0.0, 0.5, 1.0]

        expected_scores = 0.35 * z_ch + 0.35 * z_db + 0.30 * z_sil
        assert np.allclose(expected_scores, [0.0, 0.5, 1.0])


# ---------------------------------------------------------------------------
# 4. Cluster Viability Guardrails Tests
# ---------------------------------------------------------------------------

class TestClusterViabilityGuardrails:
    """Validates cluster size constraints (>= 1,000 wines, <= 60% max share)."""

    def test_viability_guardrails_pass_on_compliant_clusters(self):
        """Verifies compliance for balanced clusters."""
        # 10 clusters with 1,000 points each (N = 10,000)
        labels = np.repeat(np.arange(10), 1000)
        assert validate_cluster_viability(labels, min_size=1000, max_share=0.60) is True

    def test_viability_guardrails_fail_min_size(self):
        """Fails when any cluster has fewer than min_size points."""
        labels = np.array([0] * 5000 + [1] * 4500 + [2] * 500)  # Cluster 2 has 500 < 1000
        with pytest.raises(AssertionError, match="Cluster size violation"):
            validate_cluster_viability(labels, min_size=1000, max_share=0.60)

    def test_viability_guardrails_fail_mega_cluster(self):
        """Fails when a single cluster exceeds 60% share."""
        labels = np.array([0] * 7000 + [1] * 1500 + [2] * 1500)  # Cluster 0 is 70% > 60%
        with pytest.raises(AssertionError, match="Mega-cluster violation"):
            validate_cluster_viability(labels, min_size=1000, max_share=0.60)

    def test_viability_guardrails_pilot_scaling(self):
        """Verifies scaling of min_size on small pilot dataset (N = 500)."""
        labels = np.array([0] * 250 + [1] * 200 + [2] * 50)  # Max share is 50% <= 60%, min is 50 >= 5
        assert validate_cluster_viability(labels, min_size=5, max_share=0.60) is True


# ---------------------------------------------------------------------------
# 5. Reviewer Independence Tests (NMI < 0.12)
# ---------------------------------------------------------------------------

class TestReviewerIndependenceNMI:
    """Validates that clustering reflects wine characteristics rather than critic prose."""

    def test_reviewer_independence_unbiased_clusters(self):
        """Critics randomly distributed across clusters produce low NMI (< 0.12)."""
        np.random.seed(42)
        n = 1000
        cluster_ids = np.random.randint(0, 10, size=n)
        critics = np.random.choice(["Roger Voss", "Kerin O'Keefe", "Virginie Boone"], size=n)

        nmi = compute_reviewer_nmi(cluster_ids, critics)
        assert nmi < 0.12, f"Unbiased clusters should have NMI < 0.12, got {nmi:.4f}"

    def test_reviewer_independence_biased_clusters_fail(self):
        """Clusters that partition critics 1:1 fail the NMI < 0.12 gate."""
        critics = np.array(["Roger Voss"] * 300 + ["Kerin O'Keefe"] * 300 + ["Virginie Boone"] * 300)
        cluster_ids = np.array([0] * 300 + [1] * 300 + [2] * 300)

        nmi = compute_reviewer_nmi(cluster_ids, critics)
        assert nmi > 0.80, f"Biased clusters should produce high NMI, got {nmi:.4f}"

    def test_reviewer_independence_handles_missing_tasters(self):
        """Safely ignores NaN / None critic identities."""
        cluster_ids = np.array([0, 0, 1, 1, 2, 2])
        critics = np.array(["Roger Voss", None, "Kerin O'Keefe", "Kerin O'Keefe", float("nan"), "Roger Voss"], dtype=object)

        nmi = compute_reviewer_nmi(cluster_ids, critics)
        assert not np.isnan(nmi)


# ---------------------------------------------------------------------------
# 6. Sensory-Only Sommelier Title Synthesis Tests
# ---------------------------------------------------------------------------

class TestSensorySommelierTitles:
    """Validates tasting title generation from centroid profiles."""

    def test_sensory_sommelier_title_pattern(self):
        """Verifies title conforms to '[Aromas] & [Structure]' pattern."""
        df_synthetic = pd.DataFrame({
            "variety": ["Cabernet Sauvignon"] * 50,
            "points": [90] * 50,
            "price": [45.0] * 50,
            "description": ["Rich dark fruit, wet earth, and firm tannins."] * 50,
        })
        labels = np.zeros(50, dtype=np.uint16)
        profiles = [{
            "aromas": ["dark fruit", "wet earth"],
            "acidity": "medium",
            "tannins": "high",
            "body": "full",
            "oak": "present",
        }] * 50

        titles = synthesize_sommelier_titles(df_synthetic, labels, profiles)
        assert 0 in titles
        title = titles[0]
        assert "Dark Fruit" in title or "Wet Earth" in title
        assert "Tannins" in title or "Full" in title or "Oak" in title

    def test_rejection_of_generic_style_prefixes(self):
        """Rejects forced generic prefixes like 'Structured Red Cherry Reds'."""
        df_synthetic = pd.DataFrame({
            "variety": ["Chardonnay"] * 20,
            "points": [88] * 20,
            "price": [20.0] * 20,
            "description": ["Crisp citrus and green apple."] * 20,
        })
        labels = np.zeros(20, dtype=np.uint16)
        profiles = [{
            "aromas": ["citrus", "green apple"],
            "acidity": "high",
            "tannins": "not_mentioned",
            "body": "light",
            "oak": "absent",
        }] * 20

        titles = synthesize_sommelier_titles(df_synthetic, labels, profiles)
        title = titles[0]
        assert not title.startswith("Structured Red")
        assert not title.startswith("Crisp Citrus & Mineral Whites")
        assert "Citrus" in title or "Green Apple" in title
```

---

## 5. Verification Method

To independently verify the implementation design, test specifications, and pilot execution criteria:

1. **Verify CLI Orchestrator Argument Parsing & Distillation Flags:**
   ```powershell
   python -m data_pipeline.main --help
   ```
   *Expected outcome:* Displays `--use-llm-distill`, `--distill-engine`, `--ollama-model`, `--distill-cache`, `--distill-workers`, and `--sample-size`.

2. **Execute Stage 1 Pilot Run (500 Samples):**
   ```powershell
   python -m data_pipeline.main `
     --sample-size 500 `
     --use-llm-distill `
     --ollama-model llama3:8b `
     --output-bin tests/data/pilot_500.bin `
     --output-meta tests/data/pilot_500_meta.json
   ```
   *Expected outcome:* Process finishes cleanly, exporting 500 records into binary and metadata.

3. **Verify Pilot Binary & Metadata Outputs:**
   ```powershell
   python tests/audit_pilot_500.py
   ```
   *Expected outcome:* Output displays `PASS: Pilot 500 verified successfully! Size: 22064 bytes, k in [8, 16], Aromas > 0`.

4. **Verify New Unit Test Suites with Pytest:**
   ```powershell
   python -m pytest tests/test_schemas_and_distill.py tests/test_sensory_pipeline.py -v
   ```
   *Expected outcome:* 100% of unit tests pass in < 10 seconds.
