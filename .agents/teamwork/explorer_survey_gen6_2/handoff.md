# Comprehensive Survey and Gap Analysis Report: Gen 6 Sensory ML Pipeline & Test Suite

**Author:** `explorer_survey_gen6_2`  
**Date:** 2026-10-14  
**Project:** 3D Interactive WebGL Wine Review Data Visualization (`c:\wine_review_dataviz`)  
**Target:** Orchestrator Gen 6 (`2dc54481-0ef1-453a-b06b-5dfc0155a5b8`)  
**Scope:** Test Suite Audit, Raw Dataset Ingestion Profiling, Public Frontend Binary/Metadata Artifacts, Frontend Build Verification, and Sensory Pipeline Test Gap Analysis  

---

## 1. Observation

### 1.1 Existing Test Suite Structure (`tests/`)
A total of 17 files exist under `tests/`:
- Test modules:
  - `test_binary_contract.py` (236 lines): Unit and contract tests for the 64-byte binary header, TypedArray byte alignment (% 4 == 0, % 2 == 0), exact file size formula ($64 + 44N$), roundtrip data fidelity, and metadata JSON structure.
  - `test_neighbors.py` (212 lines): Sensory twins invariants: $(N, 5)$ shape, `uint32` dtype, strictly 0 self-loops, strictly 5 distinct neighbors per row, large index boundary safety (> 65,535), budget dupe comparisons, and 3D Bezier spline control point geometry ($CP = M + h_{arch} \hat{r}$).
  - `test_clustering.py` (219 lines): MiniBatchKMeans dynamic $k$ bounds ($k \in [8, 20]$), cluster assignment completeness, and TF-IDF cluster auto-labeling.
  - `test_ingest.py` (197 lines): CSV schema verification, hierarchical price imputation (variety+country $\rightarrow$ variety $\rightarrow$ global median), and NFKD text sanitization.
  - `test_lexicon.py` (176 lines): Canonical Sommelier Aroma Lexicon (9 families, 80+ terms) and regex term matching.
  - `test_umap.py` (162 lines): 3D UMAP projection and normalization to unit sphere.
  - `test_adversarial_m1.py` (377 lines): Ingestion edge cases, extreme price values, corrupted CSV inputs.
  - `test_adversarial_pipeline_contract_m5.py` (531 lines): Adversarial binary serialization, zero/duplicate vectors, TypedArray alignment proofs for $N \in [0, 129971]$.
  - `test_challenger_m2_resilience.py` (485 lines): Pipeline resilience, missing metadata fields, corrupt buffers.
  - `test_challenger_m3_it2_shaders.py` (422 lines): Shader math, instanced buffer layouts, bloom score thresholds ($\ge 92.0$).
  - `test_challenger_m4_adversarial.py` (186 lines): Raycasting boundaries and hover state stability.
  - `test_challenger_m5_frontend_math_and_perf.py` (268 lines): Conical spiral envelope bounds across $k \in [8, 20]$, non-linear price power curve $P(t) = 4 + t^{2.8} \times 3296$ roundtrip integer consistency.
- Verification scripts & benchmarks:
  - `audit_contract_metrics.py` (92 lines): Standalone empirical auditor for `wine_data.bin`.
  - `verify_m2_binary.py` (296 lines): Full empirical inspection script for binary buffer and metadata JSON.
  - `verify_m5_frontend_math_and_perf.ts` (613 lines): TypeScript test harness benchmarking conical geometry, Bezier splines, and 10,000 BVH raycast queries.
- Shared fixtures:
  - `conftest.py` (314 lines): Defines `MAGIC_NUMBER = 0x454E4957`, `HEADER_SIZE = 64`, `SCHEMA_VERSION = 1`, `K_NEIGHBORS = 5`, `DEFAULT_K_CLUSTERS = 14`, `RECORD_COUNT_FULL = 129971`, reference packing/unpacking oracles, and synthetic arrays fixtures.

#### Pytest Execution Status
- Executing `python -m pytest`:
  ```text
  220 passed in 10.12s
  ```
  All 220 tests in the test suite currently pass.
- Executing plain `pytest`:
  ```text
  ModuleNotFoundError: No module named 'tests'
  ModuleNotFoundError: No module named 'data_pipeline'
  ```
  Root cause: No `pytest.ini` or `pyproject.toml` exists in the project root to set `pythonpath = .`.

---

### 1.2 Raw Dataset Profile (`data/raw/winemag-data-130k-v2.csv`)
Empirical inspection of the raw CSV file on disk:
- **File size:** $52,908,706$ bytes ($50.46\text{ MB}$)
- **Dimensions:** $129,971$ rows $\times$ $14$ columns
- **Columns:**
  `['Unnamed: 0', 'country', 'description', 'designation', 'points', 'price', 'province', 'region_1', 'region_2', 'taster_name', 'taster_twitter_handle', 'title', 'variety', 'winery']`
- **Missing Values:**
  - `country`: 63 (0.05%)
  - `description`: 0 (100% populated)
  - `designation`: 37,465 (28.83%)
  - `points`: 0 (100% populated)
  - `price`: 8,996 (6.92% missing, requiring hierarchical median imputation)
  - `province`: 63 (0.05%)
  - `region_1`: 21,247 (16.35%)
  - `region_2`: 79,460 (61.14%)
  - `taster_name`: 26,244 (20.19% missing)
  - `taster_twitter_handle`: 31,213 (24.02%)
  - `title`: 0 (100% populated)
  - `variety`: 1 (0.0008%)
  - `winery`: 0 (100% populated)
- **Price Distribution:**
  - Non-null: $120,975$ ($93.08\%$)
  - Min: $\$4.00$, 25th percentile: $\$17.00$, Median (50th): $\$25.00$, Mean: $\$35.36$, 75th percentile: $\$42.00$, 95th percentile: $\$85.00$, 99th percentile: $\$155.00$, Max: $\$3,300.00$
  - Standard deviation: $\$41.02$
- **Points Distribution:**
  - Min: $80.0$, 25th percentile: $86.0$, Median: $88.0$, Mean: $88.45$, 75th percentile: $91.0$, Max: $100.0$
- **Variety Distribution:**
  - Unique varieties: 707
  - Top 10 varieties (comprising $54.88\%$ of all wines):
    1. Pinot Noir: $13,272$ ($10.21\%$)
    2. Chardonnay: $11,753$ ($9.04\%$)
    3. Cabernet Sauvignon: $9,472$ ($7.29\%$)
    4. Red Blend: $8,946$ ($6.88\%$)
    5. Bordeaux-style Red Blend: $6,915$ ($5.32\%$)
    6. Riesling: $5,189$ ($3.99\%$)
    7. Sauvignon Blanc: $4,967$ ($3.82\%$)
    8. Syrah: $4,142$ ($3.19\%$)
    9. Rosé: $3,564$ ($2.74\%$)
    10. Merlot: $3,102$ ($2.39\%$)
- **Reviewer / Taster Distribution:**
  - Unique identified tasters: 19
  - Missing tasters: $26,244$ ($20.19\%$)
  - Top critics:
    1. Roger Voss: $25,514$ ($19.63\%$ of dataset; $24.60\%$ of attributed reviews)
    2. Michael Schachner: $15,134$ ($11.64\%$)
    3. Kerin O'Keefe: $10,776$ ($8.29\%$)
    4. Virginie Boone: $9,537$ ($7.34\%$)
    5. Paul Gregutt: $9,532$ ($7.33\%$)
  - Top 5 critics authored $70,493$ reviews ($54.24\%$ of total reviews; $67.96\%$ of attributed reviews).
- **Review Description Length:**
  - Min: 3 words
  - 25th percentile: 33 words, Median: 39 words, Mean: 40.38 words, 75th percentile: 47 words, Max: 135 words
  - Short reviews ($< 8$ words): exactly 11 reviews (triggering the degenerate description filter in `data_pipeline/ingest.py`).

---

### 1.3 Existing Artifacts in `frontend/public/`

#### `frontend/public/wine_data.bin`
- **File size:** Exactly $5,718,788$ bytes
- **Formula verification:** $64 + 44 \times 129,971 = 5,718,788$ bytes ($\Delta = 0$ bytes)
- **Header unpack:**
  - Magic: `0x454E4957` (`'WINE'`)
  - Version: `1`
  - Record count $N$: $129,971$
  - Cluster count $k$: $10$
  - $k$-neighbors: $5$
  - Flags: $0$
  - Offsets:
    - Positions: $64$ (12 bytes/row, div4: True)
    - Scores: $1,559,716$ (4 bytes/row, div4: True)
    - Prices: $2,079,600$ (4 bytes/row, div4: True)
    - Clusters: $2,599,484$ (2 bytes/row, div2: True)
    - Regions: $2,859,426$ (2 bytes/row, div2: True)
    - Neighbors: $3,119,368$ (20 bytes/row, div4: True)
  - Reserved bytes: 16 bytes all $0x00$
- **Data payload sanity:**
  - Coordinates: $\|r\|_2 \in [0.00207, 0.95000011]$, Mean: $0.4938$, 0 NaNs, 0 Infs. Bounded within $0.95$.
  - Scores: $[80.0, 100.0]$, 0 NaNs, 0 Infs.
  - Prices: $[\$4.00, \$3300.00]$, 0 NaNs, 0 Infs.
  - Clusters: $[0, 9]$, exactly 10 unique IDs.
  - Regions: $[0, 1613]$, exactly 1614 unique IDs.
  - Neighbors: Shape $(129971, 5)$, dtype `uint32`.
    - **Self-loops: strictly 0** ($n_{i, m} \ne i$).
    - **Duplicate rows: strictly 0** (all 5 neighbors distinct).
    - Neighbors $> 65,535$: $321,232$ indices ($49.43\%$), proving `uint32` necessity.

#### `frontend/public/wine_meta.json`
- **File size:** $62,773,629$ bytes ($59.87\text{ MB}$)
- **Root keys:** `['version', 'record_count', 'cluster_count', 'clusters', 'regions', 'wines']`
- **Wines count:** $129,971$
- **Regions count:** $1,614$
- **Cluster breakdown (10 clusters) & The Confounded Mega-Cluster:**
  - Cluster 0: `'Structured Red Cherry Reds'`, count: $61,426$ ($47.26\%$) $\leftarrow$ **Confounded Mega-Cluster**
  - Cluster 1: `'Structured Red Cherry Reds (Pinot Noir)'`, count: $7,714$ ($5.94\%$)
  - Cluster 2: `'Crisp Citrus & Mineral Whites'`, count: $3,419$ ($2.63\%$)
  - Cluster 3: `'Crisp Citrus & Mineral Whites (Chardonnay)'`, count: $10,677$ ($8.21\%$)
  - Cluster 4: `'Crisp Citrus & Mineral Whites (Chardonnay)'`, count: $6,694$ ($5.15\%$)
  - Cluster 5: `'Structured Red Cherry Reds (Cabernet Sauvignon)'`, count: $7,889$ ($6.07\%$)
  - Cluster 6: `'Structured Oaked Reds'`, count: $10,759$ ($8.28\%$)
  - Cluster 7: `'Crisp Oaked Blends'`, count: $4,705$ ($3.62\%$)
  - Cluster 8: `'Structured Red Cherry Reds (Red Blend)'`, count: $8,590$ ($6.61\%$)
  - Cluster 9: `'Structured Oaked Reds (Chardonnay)'`, count: $8,098$ ($6.23\%$)
- **Wine object schema:**
  - Keys: `['id', 'title', 'winery', 'variety', 'points', 'price', 'cluster_id', 'region_id', 'description', 'aroma_tags']`
  - Current aroma tags coverage: $109,188$ wines ($84.01\%$) have $\ge 1$ aroma tag (from legacy regex lexicon).
  - Current structure attribute coverage: **0 wines ($0.00\%$)** have a `structure` key.

---

### 1.4 Frontend Build and Integration Test Setup

#### `frontend/package.json`
- Scripts:
  - `dev`: `vite`
  - `build`: `tsc -b && vite build`
  - `lint`: `oxlint`
  - `preview`: `vite preview`
- Key dependencies:
  - `@react-three/fiber` (`^9.8.1`), `@react-three/drei` (`^10.7.9`), `@react-three/postprocessing` (`^3.1.3`)
  - `three` (`^0.186.1`), `three-mesh-bvh` (`^0.9.15`)
  - `react` (`^19.2.8`), `react-dom` (`^19.2.8`), `tailwindcss` (`^4.3.3`), `vite` (`^8.3.0`)

#### Frontend Build Verification
- Ran `npm run build` in `frontend/`:
  ```text
  vite v8.3.3 building client environment for production...
  transforming...
  ✓ 2533 modules transformed.
  rendering chunks...
  dist/index.html                                  0.45 kB │ gzip:   0.29 kB
  dist/assets/binaryLoader.worker-PyJ6sQ1e.js      4.06 kB
  dist/assets/index-CmS0DZSm.css                  38.27 kB │ gzip:   7.32 kB
  dist/assets/index-CVlNv8rM.js                1,367.43 kB │ gzip: 377.16 kB
  ✓ built in 2.50s
  ```
  Completed with 0 TypeScript compilation errors and 0 Vite build errors.

#### Frontend Performance Benchmark (`tests/verify_m5_frontend_math_and_perf.ts`)
- Evaluated two-phase spatial indexing (PointsBVH) over production dataset ($129,971$ records):
  - Index build time: $119.62\text{ ms}$ across 10 cluster BVHs.
  - Overall raycast latency across 10,000 queries: Mean = $0.05476\text{ ms}$ ($54.76\text{ }\mu\text{s}$), Median = $0.02370\text{ ms}$, Miss culling = $0.00338\text{ ms}$ ($3.38\text{ }\mu\text{s}$). Sub-0.1 ms mean query time easily met.

---

### 1.5 Local Ollama & Python Environment Inspection
- Ollama endpoint `http://127.0.0.1:11434/api/tags`:
  - HTTP 200 OK
  - Installed models: `['llama2:7b', 'qwen2.5-coder:14b', 'qwen2.5-coder:7b', 'qwen2.5:14b', 'llama3:8b', 'llama3.1:8b']`
  - Both `llama3:8b` and `llama3.1:8b` are locally present and ready for greedy decoding distillation.
- Python packages in active environment (`C:\Users\Nandi\AppData\Local\Programs\Python\Python313`):
  - `pynndescent`: INSTALLED
  - `umap`: INSTALLED (`umap-learn`)
  - `requests`: INSTALLED
  - `sentence-transformers`: NOT INSTALLED in active Python 3.13 site-packages
  - `pydantic`: NOT INSTALLED in active Python 3.13 site-packages

---

## 2. Logic Chain

1. **Premise 1 (Existing Test Coverage):**
   - The test suite has high coverage for binary packing, 4-byte alignment, 0 self-loops, and TypedArray layout (`test_binary_contract.py`, `test_neighbors.py`, `test_adversarial_pipeline_contract_m5.py`).
   - However, the tests are written against the legacy Milestone 1-5 pipeline contracts (linear TF-IDF, $k \in [8, 20]$, regex aroma extraction, and unit sphere bound $\|r\|_2 \le 1.00001$).
2. **Premise 2 (Empirical Problem Validation):**
   - Inspection of `frontend/public/wine_meta.json` confirmed that Cluster 0 contains $61,426$ wines ($47.26\%$). This directly proves the Confounded Mega-Cluster diagnostic in `docs/FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md`.
   - Inspection of `data/raw/winemag-data-130k-v2.csv` confirmed that Roger Voss alone authored $19.63\%$ of reviews, and the top 5 critics authored over $54\%$ of the entire dataset. Without canonical reviewer-neutral reconstruction, critic prose templates confound the clusters.
   - Current `wine_meta.json` entries contain $0\%$ `structure` attributes and only legacy regex `aroma_tags` ($84.01\%$).
3. **Premise 3 (Gen 6 Requirements & Invariants):**
   - Gen 6 requires Grounded LLM Distillation with local Ollama (`llama3:8b`), 100% exact substring evidence quote verification, Canonical Reviewer-Neutral Projection, Single-Pass Global Organic Clustering with dynamic $k \in [8, 16]$, composite metric optimization ($0.35 CH + 0.35 DB + 0.30 Sil$), cluster viability guardrails ($\ge 1,000$ wines, $\le 60\%$ share), Reviewer Independence ($NMI < 0.12$), and Intra-cluster UMAP bounded within $\|r\|_2 \le 0.95$.
4. **Premise 4 (Test Gaps):**
   - Because no tests currently exist for:
     a) Substring quote verification (`quote.lower() in review.lower()`),
     b) Reviewer independence NMI score,
     c) Cluster viability guardrails ($\ge 1000$ and $\le 60\%$),
     d) Dynamic $k \in [8, 16]$ composite score optimization,
     e) Canonical sensory string builder,
     f) Sensory-only sommelier title generation,
     the current test suite cannot detect regressions or validate compliance with Gen 6.
5. **Deduction:**
   - Dedicated automated tests must be added to `tests/` covering all six Gen 6 invariants.
   - `pytest.ini` must be added to allow seamless execution of `pytest`.
   - `sentence-transformers` and `pydantic` must be installed prior to running the distillation and canonical embedding stages.

---

## 3. Caveats

1. **Ollama Execution Speed & Hardware Load:**
   - While Ollama is active with `llama3:8b`, processing all 129,971 records through local LLM generation takes hours without high-throughput GPU batching and caching. The multi-stage plan specifies Stage 1 Pilot Validation (500 records) before running the full 129k dataset. The test suite must be able to run deterministically and quickly (< 30 seconds) using unit test mocks/fixtures without waiting for 130k Ollama inferences during routine test runs.
2. **Missing Critic Names:**
   - $20.19\%$ of rows in `winemag-data-130k-v2.csv` have `NaN` for `taster_name`. The NMI calculation must either impute `'Unknown'` or filter to rows with valid taster names (the empirical calculation showed $NMI = 0.0602$ with Unknown and $0.0674$ on known tasters for the current dataset).
3. **Frontend Compatibility with Varying $k$:**
   - While `conicalLayout.ts` is fully parametric and handles dynamic $k$, the companion metadata `wine_meta.json` must be regenerated synchronously with `wine_data.bin` so cluster IDs $[0, k-1]$ and cluster names in JSON match the binary cluster IDs.

---

## 4. Conclusion & Actionable Test Gaps

### 4.1 Summary of Surveyed Artifacts
| Artifact | Path | Size | Status / Findings |
|---|---|---|---|
| **Raw Dataset** | `data/raw/winemag-data-130k-v2.csv` | 52.9 MB | 129,971 rows, 14 cols. 8,996 missing prices (6.92%). Top 5 critics = 54.24% of reviews. 11 reviews < 8 words. |
| **Binary Buffer** | `frontend/public/wine_data.bin` | 5,718,788 bytes | Byte-exact ($64 + 44 \times 129971$), 4-byte aligned, 0 self-loops, 0 duplicate rows, max radius 0.95. |
| **Metadata JSON** | `frontend/public/wine_meta.json` | 59.87 MB | 10 clusters. Mega-cluster 0 has 61,426 wines (47.26%). 0% structure attributes. |
| **Frontend Code** | `frontend/` | N/A | `npm run build` passes in 2.50s with 0 errors. React 19 + R3F + BVH raycasting. |
| **Pytest Suite** | `tests/` | 17 files | 220 tests pass via `python -m pytest`. Plain `pytest` requires `pytest.ini`. |
| **Ollama Service** | `http://127.0.0.1:11434` | Running | `llama3:8b` and `llama3.1:8b` installed and responsive. |

---

### 4.2 Comprehensive Matrix of Identified Test Gaps

| Requirement | Gap Description | Proposed Test File | Verification Assertion / Contract |
|---|---|---|---|
| **R6.1 Grounded Substring Quote Matching** | No test validates that extracted aroma evidence quotes are verbatim substrings of raw reviews, or that hallucinations are discarded. | `tests/test_distill.py` | `assert quote.lower() in raw_review.lower()` for all verified aromas; invalid quotes rejected (0% hallucination rate); varietal baseline fallback for aroma-less reviews. |
| **R6.2 Reviewer Independence NMI** | No test evaluates mutual information between cluster assignments and critic/taster identities. | `tests/test_clustering_gen6.py` | `normalized_mutual_info_score(cluster_ids, taster_names) < 0.12` on known critics. |
| **R6.3 Cluster Size Viability Guardrails** | Existing tests allow any cluster size distribution (allowing 47.26% mega-clusters). | `tests/test_clustering_gen6.py` | For all clusters $c \in [0, k^*-1]$: `count >= 1000` and `(count / N) <= 0.60`. |
| **R6.4 Dynamic $k \in [8, 16]$ & Composite Score** | `test_clustering.py` uses old range $[8, 20]$ and only optimizes Calinski-Harabasz, ignoring Silhouette and composite weighting. | `tests/test_clustering_gen6.py` | Evaluates $k \in [8, 16]$; verifies composite formula: $\text{Score}(k) = 0.35 \tilde{z}_{CH} + 0.35 \tilde{z}_{DB} + 0.30 \tilde{z}_{Sil}$. |
| **R6.5 Canonical Reviewer-Neutral Reconstruction** | No test verifies construction of canonical sensory prompt strings from structured facts. | `tests/test_embedding_gen6.py` | Formats: `Varietal: {variety}. Aromas: {aromas_str}. Palate: {structure_str}.` Discards critic prose templates. Handles aroma-less reviews with standard varietal fallback. |
| **R6.6 Sensory-Only Sommelier Titles** | Current tests validate legacy TF-IDF labels (`Structured Red Cherry Reds`). | `tests/test_clustering_gen6.py` | Verifies titles generated from centroid tasting notes (aromas, varietal, structure), rejecting generic classification tags. |
| **R6.7 Intra-Cluster Unit Sphere Boundedness** | Current tests check $\|r\|_2 \le 1.00001$. | `tests/test_umap_gen6.py` | Local coordinates per cluster centered at $(0, 0, 0)$ and strictly $\|r\|_2 \le 0.95$. |
| **Pytest Configuration** | Running `pytest` directly in root fails collection due to missing `sys.path`. | `pytest.ini` | Add root `pytest.ini` with `[pytest]\npythonpath = .` so both `pytest` and `python -m pytest` succeed. |

---

## 5. Verification Method

To independently verify all findings and empirical metrics documented in this report:

1. **Verify Existing Pytest Suite:**
   ```powershell
   python -m pytest -v
   ```
   *Expected outcome:* 220 passed in ~10 seconds.

2. **Verify Frontend Build:**
   ```powershell
   cd frontend
   npm run build
   ```
   *Expected outcome:* Vite production build succeeds in < 3 seconds with 0 TypeScript errors.

3. **Verify Binary File and Mega-Cluster Invariants:**
   ```powershell
   python tests/audit_contract_metrics.py
   ```
   *Expected outcome:* File size is exactly $5,718,788$ bytes, magic is `0x454E4957`, 0 self-loops, 0 duplicate rows, and cluster count is 10.

4. **Verify Mega-Cluster 0 Imbalance in Current Metadata:**
   ```powershell
   python -c "import json; m=json.load(open('frontend/public/wine_meta.json', encoding='utf-8')); print(m['clusters'][0]['name'], m['clusters'][0]['count'], f\"{m['clusters'][0]['count']/m['record_count']*100:.2f}%\")"
   ```
   *Expected outcome:* `Structured Red Cherry Reds 61426 47.26%`.

5. **Verify Local Ollama Service:**
   ```powershell
   python -c "import requests; print(requests.get('http://127.0.0.1:11434/api/tags').json()['models'])"
   ```
   *Expected outcome:* Response includes `llama3:8b` and `llama3.1:8b`.
