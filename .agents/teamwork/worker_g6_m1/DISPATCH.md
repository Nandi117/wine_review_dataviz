## 2026-10-14T11:19:48Z

You are worker_g6_m1.
Your working directory is: c:\wine_review_dataviz\.agents\teamwork\worker_g6_m1\
Your project root is: c:\wine_review_dataviz

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

MANDATORY FIRST STEP:
Read c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md (specifically ## 2026-10-14T10:58:10Z).
Also read:
- c:\wine_review_dataviz\docs\FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md
- c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_1\handoff.md (Detailed code designs for schemas.py, distill.py, Ollama client, quote validation, and cache)
- c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_2\handoff.md (Detailed code designs for canonical embedding builder, BGE model loading, dynamic k in [8, 16], viability guardrails, and sensory titles)
- c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_3\handoff.md (Detailed code designs for CLI flags in main.py, pilot validation execution, and unit tests)

Your Exclusive Write Ownership:
- data_pipeline/schemas.py
- data_pipeline/distill.py
- data_pipeline/embedding.py
- data_pipeline/clustering.py
- data_pipeline/main.py
- data_pipeline/config.py
- tests/test_schemas_and_distill.py
- tests/test_sensory_pipeline.py
- tests/data/pilot_500.bin
- tests/data/pilot_500_meta.json

Your Implementation Tasks for Milestone G6-M1:
1. Environment: Run `pip install pydantic sentence-transformers` to install missing packages.
2. Implement `data_pipeline/schemas.py`: Exact Pydantic models ExtractedAroma and WineSensoryExtraction with strict Literal enums.
3. Implement `data_pipeline/distill.py`:
   - Connection to local Ollama llama3:8b (http://127.0.0.1:11434/api/generate) with format="json", temperature=0.0.
   - Master sommelier system prompt.
   - Deterministic quote verification `assert quote.lower() in raw_review.lower()`.
   - Thread-safe resumable JSONL cache at data_pipeline/cache/distill_cache.jsonl keyed by SHA-256 hash.
   - Varietal baseline fallback.
   - Parallel batch execution with ThreadPoolExecutor(concurrency=4).
4. Update `data_pipeline/embedding.py`:
   - Canonical prompt string builder: `Varietal: {variety}. Aromas: {aromas_str}. Palate: {structure_str}.`
   - BAAI/bge-small-en-v1.5 embedding via SentenceTransformer, strictly 384D, L2 normalized.
5. Update `data_pipeline/clustering.py`:
   - Dynamic k in [8, 16] evaluation with composite score: 0.35 CH + 0.35 DB + 0.30 Sil.
   - Cluster viability guardrails (min_size >= 1000, max_share <= 0.60, scaled for pilot).
   - Sensory-only sommelier title synthesis from centroid profiles.
6. Update `data_pipeline/main.py`:
   - Add CLI flags: --use-llm-distill, --distill-engine, --ollama-model, --sample-size, --distill-workers, etc.
   - Wire up the distillation stage into the main pipeline.
7. Implement comprehensive unit tests:
   - `tests/test_schemas_and_distill.py`
   - `tests/test_sensory_pipeline.py`
8. Execute Stage 1 Pilot Validation (500 samples):
   - Command: `python -m data_pipeline.main --sample-size 500 --use-llm-distill --ollama-model llama3:8b --output-bin tests/data/pilot_500.bin --output-meta tests/data/pilot_500_meta.json`
   - Validate binary output: exact size 64 + 44 * 500 = 22,064 bytes, 4-byte aligned, 0 self-loops, and metadata JSON.
9. Verification: Run `python -m pytest tests/` and ensure 100% of tests pass.

When complete, write your handoff report to `c:\wine_review_dataviz\.agents\teamwork\worker_g6_m1\handoff.md`, update your `progress.md`, and notify orchestrator Gen 6 (Conv ID: 2dc54481-0ef1-453a-b06b-5dfc0155a5b8).
