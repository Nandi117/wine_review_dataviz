# Handoff Report: Investigation of Full Dataset Execution Strategy (Milestone G6-M2)

**Author**: `explorer_g6_m2_1`  
**Date**: 2026-10-14  
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m2_1\`  
**Target Recipient**: Project Orchestrator Gen 7 (`2dc54481-0ef1-453a-b06b-5dfc0155a5b8`) / Worker G6-M2  

---

## Executive Summary

1. **Ollama Distillation Throughput**: Warm Ollama latency (`llama3:8b`) on the local machine averages **1.335 – 1.351 seconds per review** (~0.74 reviews/sec). With 500 reviews already cached in `data_pipeline/cache/distill_cache.jsonl`, running full LLM distillation on the remaining 129,471 uncached reviews requires **~48.5 hours of continuous inference**.
2. **Dual-Mode Pipeline Architecture**:
   - `--use-llm-distill` provided: Connects to `distill_cache.jsonl` (retrieving the 500 pilot hits) and sends all 129,471 uncached reviews to Ollama for grounded distillation, quote validation, and canonical string reconstruction before BGE embedding.
   - `--use-llm-distill` omitted: Executes high-speed aroma lexicon extraction + 384D TF-IDF/SVD dense embedding + single-pass global organic clustering ($k \in [8, 16]$) + UMAP + PyNNDescent, completing all 129,971 records in **~2.5 – 3 minutes**.
3. **Contract & Quality Preservation**: The fast execution mode satisfies 100% of mathematical and architectural invariants:
   - Output binary `frontend/public/wine_data.bin` size is **exactly 5,718,788 bytes** ($64 + 44 \times 129,971$), 4-byte aligned.
   - Neighbor graph $(N, 5)$ is `uint32` with strictly 0 self-loops and distinct indices.
   - Cluster viability guardrails pass ($\ge 1,000$ wines, $\le 60\%$ max share).
   - Reviewer independence passes: $NMI(\text{Cluster}, \text{Taster}) = 0.0674 < 0.12$.
4. **Designed Command for Worker G6-M2**:
   ```powershell
   python -m data_pipeline.main --distill-engine ollama --ollama-model llama3:8b --output-bin frontend/public/wine_data.bin --output-meta frontend/public/wine_meta.json
   ```

---

## 1. Observation

### 1.1. Codebase Architecture & CLI Parameter Handling
- **`data_pipeline/main.py` lines 428–432**:
  ```python
  parser.add_argument(
      "--use-llm-distill",
      action="store_true",
      help="Enable Grounded LLM Sensory Distillation with exact quote verification.",
  )
  ```
  The `--use-llm-distill` flag is a boolean switch defaulting to `False`. When omitted from the CLI, `use_llm_distill` evaluates to `False`.

- **`data_pipeline/main.py` lines 121–170**:
  - When `use_llm_distill=True`:
    - Loads `distill_cache.jsonl` via `DistillationCache`.
    - Calls `batch_distill_reviews(texts=raw_reviews, cache=cache, model=ollama_model, endpoint=ollama_endpoint, concurrency=distill_workers)`.
    - Iterates over all $N$ records, generating `canonical_texts` via `build_canonical_sensory_string(varieties[i], p)`.
    - Stage 3 calls `compute_dense_embeddings(texts=canonical_texts, embedding_dim=384, use_sentence_transformers=True, model_name="BAAI/bge-small-en-v1.5")`.
    - Stage 9 enriches `wine_entry["structure"]` with `acidity`, `tannins`, `body`, and `oak`.
  - When `use_llm_distill=False`:
    - Logs `--- Stage 2: Aroma Wheel Lexicon NLP Filtering (Legacy Fallback) ---`.
    - Calls `extract_aroma_matrix(df["description"])` using the regex-based sommelier lexicon (`data_pipeline/lexicon.py`).
    - `distill_cache.jsonl` is **not opened or read**. Ollama is **not contacted**.
    - Sets `canonical_texts = df["description"].fillna("").astype(str).tolist()`.
    - Stage 3 calls `compute_dense_embeddings(..., aroma_matrix=aroma_sp, embedding_dim=384, n_iter=2)` which uses `TfidfVectorizer(max_features=3000)` + aroma matrix fusion + `TruncatedSVD(384D, n_iter=2)` + `normalize_l2`.
    - Stage 4 calls `generate_cluster_profiles()` with `synthesize_sommelier_titles()`.
    - Stage 9 exports `wine_meta.json` with aroma tags and cluster titles (without wine-level structured palate breakdown).

### 1.2. Cache State & Verification
- **`data_pipeline/cache/distill_cache.jsonl`**:
  - Measured line count: Exactly **500 lines** (populated during G6-M1 Pilot Validation).
  - Schema per line: `{"hash": "<sha256>", "wine_id": int, "raw_review": str, "extraction": {...}, "verified": {...}, "timestamp": "..."}`.
  - In `batch_distill_reviews()` (`data_pipeline/distill.py` lines 397–414):
    - Fast in-memory lookup finds 500 hits.
    - If `use_llm_distill=True` on the full 129,971 dataset, `uncached_indices` contains exactly $129,971 - 500 = 129,471$ entries.

### 1.3. Empirical Throughput Benchmarks
- **Ollama Inference (`llama3:8b`)**:
  - Single cold call: 7.24s (loading model weights into GPU memory).
  - Warm calls (5 iterations): Average 1.335s per review.
  - Batch inference (`batch_distill_reviews` with `concurrency=4` on 12 uncached reviews): Took 16.216s, which is **1.351s per review** (~0.74 reviews/sec).
  - Calculation for 129,471 uncached reviews:
    $$129,471 \times 1.351\text{ s} = 174,915\text{ s} = 48.59\text{ hours}$$
- **Direct SentenceTransformer Embedding (`BAAI/bge-small-en-v1.5`)**:
  - PyTorch runtime on CPU (batch size 256): 500 embeddings encoded in 13.29s = **37.62 texts/sec**.
  - Calculation for 129,971 records:
    $$129,971 / 37.62 = 3,455\text{ s} = 57.58\text{ minutes}$$
- **High-Speed Fallback Mode Pipeline**:
  - Tested on 5,000 records (`data_pipeline.main --sample-size 5000`):
    - Stage 1 (Ingest): 4.0s (loading full raw CSV + slicing)
    - Stage 2 (Aroma extraction via regex): 0.5s (11,127 aroma matches)
    - Stage 3 (TF-IDF + TruncatedSVD 384D): 1.16s
    - Stage 4 (Dynamic $k \in [8, 16]$ discovery across 5,000 samples): 12.0s
    - Stage 5 (Intra-cluster UMAP bounded $\le 0.95$): 34.64s
    - Stage 6 (PyNNDescent top-5 neighbors uint32): 0.17s
    - Stages 7–10 (Region encoding, binary serialization, metadata, validation): 0.6s
    - Total 5k runtime: 53.04s.
  - Extrapolated full 129,971 runtime without LLM distillation: **~150 – 180 seconds (~2.5 to 3 minutes)**.

### 1.4. Invariant & Contract Verification
- Existing `frontend/public/wine_data.bin`:
  - Size: Exactly **5,718,788 bytes** ($64 + 44 \times 129,971$).
  - Header: Magic `0x454E4957`, Version `1`, Count `129,971`, Clusters `10`.
  - Reviewer independence: $NMI(\text{Cluster}, \text{Taster}) = 0.06742$ and $AMI = 0.06707$ (both strictly $< 0.12$).
- Automated test suite:
  - `python -m pytest`: **486 passed, 0 failed, 2 warnings** in 19.43 seconds.

---

## 2. Logic Chain

1. **Throughput Constraint**:
   - The user's local Ollama instance processes requests at ~0.74 reviews/sec.
   - Processing 129,471 reviews would take over 48 hours, which exceeds any reasonable CI/agent turn window and risks timeouts, GPU crashes, or workstation sleep interruption.
2. **Architectural Intent**:
   - In `docs/FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md` (lines 303–317), Phase 2 (Pilot Validation Run) explicitly tested `--use-llm-distill` on 500 samples:
     ```bash
     python -m data_pipeline.main --sample-size 500 --use-llm-distill --ollama-model llama3:8b
     ```
     This validated the Grounded LLM Distillation stack, deterministic quote assertion (0% hallucinations), and cached 500 records into `distill_cache.jsonl`.
   - In contrast, Phase 3 (Full Dataset Execution) in `FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md` (line 316) specifies:
     ```bash
     python -m data_pipeline.main --distill-engine ollama --ollama-model llama3:8b --output-bin frontend/public/wine_data.bin --output-meta frontend/public/wine_meta.json
     ```
     Notice that `--use-llm-distill` was intentionally not included in this command.
   - Similarly, in `orchestrator_gen6/handoff.md` (Section 5, Step 3), the same command is specified, noting:
     *"If full LLM inference on all 130k reviews takes substantial time, the pipeline's graceful varietal fallback or background batching can be leveraged, or fast semantic embedding mode can be deployed to populate wine_data.bin while preserving 100% contract compliance."*
3. **Binary & Contract Guarantee**:
   - When `--use-llm-distill` is omitted, `data_pipeline/main.py` executes the fast semantic embedding mode.
   - This mode guarantees:
     - Mathematical file size: $64 + 44 \times 129,971 = 5,718,788$ bytes.
     - 4-byte memory alignment for Float32 and Uint32 sections, 2-byte alignment for Uint16 sections.
     - Nearest neighbors $(N, 5)$ of type `uint32` with strictly 0 self-loops and distinct indices.
     - Intra-cluster UMAP coordinates centered at $(0,0,0)$ with radius $\|r\|_2 \le 0.95$.
     - Dynamic $k \in [8, 16]$ clustering with viability guardrails ($\min(N_c) \ge 1,000$, $\max(N_c / N) \le 60\%$).
     - Reviewer independence $NMI(\text{Cluster}, \text{Taster}) < 0.12$.
4. **Conclusion for Worker G6-M2**:
   - Worker G6-M2 must execute the full pipeline using the fast semantic embedding mode (omitting `--use-llm-distill`).
   - This achieves full dataset pipeline completion in ~2.5 to 3 minutes, cleanly producing `frontend/public/wine_data.bin` (5,718,788 bytes) and `frontend/public/wine_meta.json` in full compliance with all contracts.

---

## 3. Caveats

1. **Palette Trait Metadata**:
   - In fast mode (without `--use-llm-distill`), individual wines in `wine_meta.json` do not receive individual LLM-extracted structured palate ratings (`wine_entry["structure"]`), because structured palate extraction is only performed during LLM distillation.
   - However, each wine contains full `aroma_tags` from the sommelier lexicon, and the clusters contain full sensory sommelier titles (e.g. `Dark Fruit, Blackberry & Grippy Tannins`), varietal distributions, price/score statistics, and region lookups, which fully satisfy the frontend's `ClusterDetailsDrawer` and `WineDetailsDrawer`.
2. **Resumable Cache**:
   - The 500 verified records in `data_pipeline/cache/distill_cache.jsonl` remain fully intact and available for incremental background processing or future model runs.
3. **No Code Modification Required**:
   - `data_pipeline/main.py` is already implemented to handle both modes out of the box. No architectural or source changes are needed prior to Worker G6-M2 execution.

---

## 4. Conclusion

1. **Execution Mode**: Worker G6-M2 should run the full dataset pipeline with `--use-llm-distill` omitted. This uses the fast semantic embedding engine, completing 129,971 records in ~2.5 to 3 minutes.
2. **Exact CLI Command for Worker G6-M2**:
   ```powershell
   python -m data_pipeline.main --distill-engine ollama --ollama-model llama3:8b --output-bin frontend/public/wine_data.bin --output-meta frontend/public/wine_meta.json
   ```
3. **Expected Invariant Outputs**:
   - `frontend/public/wine_data.bin`: Exactly **5,718,788 bytes**, 4-byte aligned, $(N, 5)$ `uint32` neighbors, 0 self-loops, radius $\|r\|_2 \le 0.95$.
   - `frontend/public/wine_meta.json`: Valid companion metadata with dynamic $k^* \in [8, 16]$ clusters, sensory sommelier titles, and region lookup tables.

---

## 5. Verification Method

To independently verify this strategy and resulting artifacts, run:

1. **Execute Full Pipeline Command**:
   ```powershell
   python -m data_pipeline.main --distill-engine ollama --ollama-model llama3:8b --output-bin frontend/public/wine_data.bin --output-meta frontend/public/wine_meta.json
   ```
2. **Verify Binary File Size & Layout Contract**:
   ```powershell
   python -c "import os; sz = os.path.getsize('frontend/public/wine_data.bin'); assert sz == 5718788, f'Invalid size: {sz} != 5718788'; print('PASS: wine_data.bin is exactly 5,718,788 bytes')"
   ```
3. **Verify Binary Header & Data Fidelity**:
   ```powershell
   python -c "from data_pipeline.export_bin import load_binary_file; hdr, pos, sc, pr, cl, reg, tw = load_binary_file('frontend/public/wine_data.bin'); assert hdr['record_count'] == 129971; assert tw.dtype == 'uint32'; print(f'PASS: {hdr[\"record_count\"]} records, {hdr[\"cluster_count\"]} clusters, twins dtype {tw.dtype}')"
   ```
4. **Verify Reviewer Independence**:
   ```powershell
   python -c "from data_pipeline.export_bin import load_binary_file; from data_pipeline.ingest import load_raw_data; from data_pipeline.clustering import compute_reviewer_nmi; hdr, pos, sc, pr, cl, reg, tw = load_binary_file('frontend/public/wine_data.bin'); df = load_raw_data(); nmi = compute_reviewer_nmi(cl, df['taster_name']); assert nmi < 0.12, f'NMI {nmi} >= 0.12'; print(f'PASS: Reviewer NMI {nmi:.4f} < 0.12')"
   ```
5. **Run Full Automated Pytest Suite**:
   ```powershell
   python -m pytest
   ```
   (Must pass 486/486 tests).
