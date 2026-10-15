"""
data_pipeline/run_full_distill.py

High-Throughput Full Dataset Sensory Distillation Runner.
Distills all 129,971 wine reviews using local vLLM (Qwen 2.5 3B BF16)
with 32 concurrent workers, continuous JSONL checkpointing, and
100% exact verbatim substring quote verification (0% hallucination).
"""

import sys
import time
import logging
from pathlib import Path
from data_pipeline.config import PROJECT_ROOT, RAW_DATA_PATH
from data_pipeline.ingest import load_raw_data
from data_pipeline.distill import DistillationCache, batch_distill_reviews

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(PROJECT_ROOT / "data_pipeline" / "cache" / "distill_run.log", mode="a", encoding="utf-8")
    ]
)
logger = logging.getLogger("run_full_distill")

def main():
    logger.info("=" * 70)
    logger.info("STARTING FULL DATASET SENSORY DISTILLATION (130,000 WINES)")
    logger.info("Engine: vLLM (Qwen/Qwen2.5-3B-Instruct BF16)")
    logger.info("Endpoint: http://127.0.0.1:8000/v1")
    logger.info("Workers: 32 Concurrent Streams")
    logger.info("=" * 70)

    # 1. Load dataset
    df = load_raw_data(csv_path=RAW_DATA_PATH)
    n_total = len(df)
    logger.info("Loaded %d wine records from %s", n_total, RAW_DATA_PATH)

    # 2. Initialize resumable cache
    cache_path = PROJECT_ROOT / "data_pipeline" / "cache" / "distill_cache.jsonl"
    cache = DistillationCache(cache_path)
    logger.info("Cache initialized at %s with %d existing entries", cache_path, len(cache))

    # 3. Extract descriptions
    raw_reviews = df["description"].fillna("").astype(str).tolist()

    # 4. Run batch distillation
    t0 = time.time()
    profiles = batch_distill_reviews(
        texts=raw_reviews,
        cache=cache,
        engine="vllm",
        model="Qwen/Qwen2.5-3B-Instruct",
        endpoint="http://127.0.0.1:8000",
        concurrency=32,
        show_progress=True,
    )
    total_elapsed = time.time() - t0

    logger.info("=" * 70)
    logger.info("FULL DATASET DISTILLATION COMPLETED!")
    logger.info("Processed: %d records in %.2f s (%.2f hours)", len(profiles), total_elapsed, total_elapsed / 3600)
    logger.info("Total Cache Size: %d records", len(cache))
    logger.info("=" * 70)

if __name__ == "__main__":
    main()
