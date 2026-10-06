# Dispatch — Worker M1 (Python Data Pipeline Core)

**Identity**: Worker M1 (`teamwork_preview_worker`)
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\worker_m1`
**Parent**: Project Orchestrator (`c9c79f42-c6c6-4389-8dbd-4889342e1823`)

## Mandatory Integrity Warning
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

## Objective & Scope
Implement Milestone 1: Python Data Pipeline Core according to `ORIGINAL_REQUEST.md`, `PROJECT.md`, and the architectural designs produced by the 3 Milestone 1 Explorers.

### Exclusively Owned Files:
- `data_pipeline/__init__.py`
- `data_pipeline/config.py`
- `data_pipeline/ingest.py`
- `data_pipeline/lexicon.py`
- `data_pipeline/clustering.py`

### Implementation Tasks:
1. `data_pipeline/ingest.py`:
   - Follow specifications in `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_1\exploration_report.md`.
   - Implement `load_raw_data()`, `impute_missing_prices()`, and `sanitize_text()`.
   - Preserve 100% of 129,971 records. Impute 8,996 missing prices hierarchically ((variety, country) -> variety -> global median $25.00). Strict float32 for points/prices, string IDs, fillna "Unknown" for categorical columns.
2. `data_pipeline/lexicon.py`:
   - Follow specifications in `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_2\exploration_report.md`.
   - Implement full 199-term sommelier aroma hierarchy across 9 families (including all required anchor bi-grams: "black cherry", "dark plum", "french oak", "green apple", "meyer lemon", "white pepper", "crushed gravel", "baking spice", "orange blossom", "cigar box", "dried herb", "vanilla bean", etc.).
   - Implement `extract_aroma_bigrams()` and batch feature extraction.
3. `data_pipeline/clustering.py`:
   - Follow specifications in `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_3\exploration_report.md`.
   - Implement `evaluate_optimal_k()`, `fit_macro_clusters()`, and `auto_label_clusters()`.
   - Implement dynamic $k \in [8, 20]$ evaluation using `MiniBatchKMeans`, Calinski-Harabasz, Davies-Bouldin, and subsampled Silhouette metrics.
   - Implement TF-IDF cluster profiling and rule-based sommelier title synthesis.

### Verification:
Worker MUST execute `python -m pytest tests/test_ingest.py tests/test_lexicon.py tests/test_clustering.py` and document passing test execution results in `handoff.md`.
Communicate completion back to the parent orchestrator via `send_message`.

## 2026-10-06T15:22:21Z
Implement Milestone 1 (Python Data Pipeline Core):
- Exclusively owned files: data_pipeline/__init__.py, data_pipeline/config.py, data_pipeline/ingest.py, data_pipeline/lexicon.py, data_pipeline/clustering.py
- Consult Explorer reports: explorer_m1_1, explorer_m1_2, explorer_m1_3
- Run tests: execute python -m pytest tests/test_ingest.py tests/test_lexicon.py tests/test_clustering.py and ensure all tests pass.
- Deliver handoff.md and send completion message to parent orchestrator.
