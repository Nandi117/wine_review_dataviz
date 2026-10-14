# Original User Request

## 2026-10-06T14:48:34Z

# Teamwork Project Prompt — Draft

> Status: Launched
> Goal: Craft prompt → get user approval → delegate to teamwork_preview
> Requested team: [none — teamwork routes from the description]

Build a 3D interactive WebGL data visualization dashboard for 130,000 wine reviews. It includes a Python ML data pipeline (NLP, dynamic macro clustering, UMAP) that exports a custom binary payload, and a highly performant React Three Fiber frontend using shadcn/ui and CPU raycasting.

Working directory: c:\wine_review_dataviz
Integrity mode: development

## Requirements

### R1. Python Data Pipeline (Phase 1 & 2)
Implement data ingestion for `winemag-data-130k-v2.csv`. Use a hardcoded industry-standard aroma lexicon to filter NLP bi-grams. Dynamically evaluate the optimal number of macro clusters ($k$) using ML metrics. Reduce dimensionality with UMAP. Export a zero-parse custom binary `.bin` buffer (Float32Array/Uint16Array) containing coordinates, scores, prices, cluster IDs, and precomputed top 5 neighbor indices.

### R2. WebGL Frontend (Phase 3 & 4)
Build a React Three Fiber application that loads the `.bin` file via Web Workers. Use a single `InstancedMesh` for 130k nodes, arranging the $k$ clusters into an inverted cone shape. Layer `shadcn/ui` components for sliders and region selectors. Use `three-mesh-bvh` for performant hover raycasting that draws 3D Bezier splines to neighbor nodes.

### R3. Version Control & Testing
Commit your work regularly with clear messages. Write automated tests for the Python data pipeline logic.

## Acceptance Criteria

### Automated Verification
- [ ] `pytest` runs successfully, validating the `.bin` export format and data shapes.
- [ ] `npm run build` succeeds without any TypeScript or Vite build errors.

### Visual Verification (Agent-as-Judge)
- [ ] An independent agent can launch the dev server, navigate to the site, and verify the 3D canvas mounts without console errors.
- [ ] An independent agent verifies that the UI overlay (sliders, region selector) is visible and accessible.


## 2026-10-14T10:58:10Z

# Teamwork Project Prompt — Draft

> Status: Launched  
> Goal: Craft prompt → get user approval → delegate to teamwork_preview  
> Requested team: [none — teamwork routes from the description]  
> Execution Scope: Stage 1 Pilot Validation (500 samples) first to verify Ollama extraction speed, quote verification, and binary export before initiating the full 130k run.

Execute the upgraded sensory ML pipeline for the 3D WebGL Wine Review Data Visualization dashboard (`c:\wine_review_dataviz`), strictly implementing the finalized architecture in `docs/FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md`.

Working directory: `c:\wine_review_dataviz`  
Integrity mode: development  

---

## Project Overview

The current data pipeline clusters 129,971 wine reviews into a binary buffer, but suffers from three critical issues:
1. **The Confounded Mega-Cluster:** Classical TF-IDF lumps 47.26% of wines into a single cluster due to overlapping critic vocabulary.
2. **Exact-Match Aroma Extraction Blindspots:** Regex missing plurals, morphological derivatives, and sommelier metaphors.
3. **Reviewer Stylometric Confounding:** Top critics (e.g. Roger Voss with 19.6% of reviews) bias clustering toward critic prose rather than wine characteristics.

This project upgrades the pipeline to:
- **Grounded LLM Distillation:** Extract physical aromas and palate structures using local Ollama (`llama3:8b`) with 100% exact substring evidence quote verification (0% hallucinations) and checkpointed SQLite/JSONL cache.
- **Canonical Reviewer-Neutral Projection:** Rebuild standardized sensory sentences before embedding with `BAAI/bge-small-en-v1.5` (384D L2-normalized).
- **Single Global Organic Clustering:** Single-pass global clustering on the 384D manifold with dynamic $k \in [8, 16]$ (composite CH, DB, Silhouette score). Cluster sizes are unconstrained and organic (embracing natural density, e.g. large red wine clusters), with viability guardrails ($\ge 1,000$ wines, $\le 60\%$ max share).
- **Sensory-Only Sommelier Titles:** Centroid-synthesized tasting titles (e.g., *"Dark Fruit, Wet Earth & Grippy Tannins"*).
- **Intra-Cluster UMAP & Nearest Neighbors:** 3D coordinates per cluster centered at $(0,0,0)$ within $\|r\|_2 \le 0.95$, and PyNNDescent cosine $(N, 5)$ `uint32` nearest neighbors with strictly 0 self-loops.
- **Strict WebGL Binary Contract:** Zero-parse `wine_data.bin` of exactly $64 + 44 \times 129,971 = 5,718,788$ bytes (4-byte aligned) and `wine_meta.json`.
- **Frontend Verification:** Full compatibility with the existing React Three Fiber application, dynamic conical layout, Bezier splines, `ClusterDetailsDrawer`, and `WineDetailsDrawer`.

---

## Detailed Requirements

### R1. Grounded LLM Sensory Distillation (`data_pipeline/distill.py`, `data_pipeline/schemas.py`)
- Connect to local Ollama instance (`http://127.0.0.1:11434/api/generate`) using installed model `llama3:8b` (or `llama3.1:8b`) with greedy decoding (temperature = 0.0).
- Extract structured sensory traits:
  - `aromas`: list of `{aroma: str, evidence_quote: str}`.
  - `acidity`, `tannins`, `body`: literal `"low"`, `"medium"`, `"high"`, `"not_mentioned"`.
  - `oak`: literal `"present"`, `"absent"`, `"not_mentioned"`.
- Implement robust checkpointing using SQLite or JSONL (`data_pipeline/cache/distill_cache.jsonl`), allowing instantaneous resumption if interrupted.
- Enforce deterministic Python validation: `assert quote.lower() in raw_review.lower()`. Discard any unverified aromas (guaranteeing 0% hallucination).
- Graceful varietal fallback for aroma-less or non-evaluative reviews (~7.8%).
- Provide CLI flags `--sample-size <N>`, `--use-llm-distill`, `--distill-engine ollama`, and `--ollama-model llama3:8b`.

### R2. Canonical Projection & Bi-Encoder Embeddings (`data_pipeline/embedding.py`)
- Reconstruct critic-neutral standardized sensory prompt strings:
  `Varietal: {variety}. Aromas: {aromas_str}. Palate: {structure_str}.`
- Embed strings using `BAAI/bge-small-en-v1.5` (or `sentence-transformers/all-MiniLM-L6-v2`) into strictly 384-dimensional dense vectors.
- L2-normalize vectors: $\|E_i\|_2 = 1.0$ (mapping to unit cosine hypersphere).

### R3. Single-Pass Global Organic Clustering (`data_pipeline/clustering.py`)
- Cluster all 129,971 wines in a single global pass on the 384D L2-normalized hypersphere without artificial size caps or rigid tier walls.
- Dynamic $k$ discovery: evaluate candidate $k \in [8, 16]$ using MiniBatchKMeans, computing Calinski-Harabasz ($CH$), Davies-Bouldin ($DB$), and subsampled Silhouette ($Sil$) across 5,000 samples.
- Maximize the min-max normalized composite metric:
  $$\text{Score}(k) = 0.35 \cdot \tilde{z}_{CH}(k) + 0.35 \cdot \tilde{z}_{DB}(k) + 0.30 \cdot \tilde{z}_{Sil}(k)$$
- Enforce viability guardrails: every cluster has $\ge 1,000$ wines, and no single cluster exceeds $60\%$ share.
- Generate sensory-only sommelier titles for all $k^*$ clusters using centroid statistics (top verified aromas, dominant varietals, structural profile), avoiding artificial style categorizations.

### R4. Intra-Cluster UMAP 3D Topography & Nearest Neighbors (`data_pipeline/umap_model.py`, `data_pipeline/neighbors.py`)
- Fit UMAP per cluster to project 384D vectors to 3D local coordinates $(x, y, z)$.
- Center each cluster at $(0, 0, 0)$ and bound radii such that $\|r\|_2 \le 0.95$.
- Compute sensory twin graph using PyNNDescent ($k=5$, metric="cosine") on 384D canonical embeddings.
- Ensure strictly 0 self-loops ($n_{i, m} \ne i$) and unique neighbor indices across all $N$ records.
- Format nearest neighbors as an $(N, 5)$ array of `uint32` (preventing 16-bit integer overflow).

### R5. Zero-Parse Binary Serialization & Metadata Generation (`data_pipeline/export_bin.py`)
- Binary buffer layout (`wine_data.bin`):
  - 64-byte Header: Magic `0x454E4957` (`'WINE'`), Version `1`, Count `129,971`, Cluster Count $k^*$, offsets for 6 columnar sections.
  - Columnar payload (strictly 4-byte aligned):
    - Positions: `Float32Array[3N]` (12 bytes/row)
    - Scores: `Float32Array[N]` (4 bytes/row)
    - Prices: `Float32Array[N]` (4 bytes/row)
    - Clusters: `Uint16Array[N]` (2 bytes/row)
    - Regions: `Uint16Array[N]` (2 bytes/row)
    - Neighbors: `Uint32Array[5N]` (20 bytes/row)
  - Mathematical file size invariant:
    $$\text{File Size} = 64 + 44 \times 129,971 = \mathbf{5,718,788 \text{ bytes}}$$
- Companion metadata (`wine_meta.json`):
  - Ingests verified aroma tags and structural attributes for each wine.
  - Ingests sensory cluster titles, summary distributions, and region lookup tables for the frontend drawers.

### R6. Automated Testing & Frontend Integration Verification
- Maintain and expand `pytest` test suite covering:
  - Binary header format, offset alignment (% 4 == 0), and exact byte length ($5,718,788$).
  - Neighbor array shape $(N, 5)$, `uint32` dtype, and 0 self-loops.
  - Cluster viability checks ($\ge 1,000$ wines, $\le 60\%$ max share).
  - Reviewer independence test: NMI(Cluster, Taster) $< 0.12$.
  - 100% exact substring match test for LLM evidence quotes.
- Ensure `npm run build` in `frontend/` succeeds cleanly with 0 TypeScript or Vite warnings/errors.
- Visual agent-as-judge inspection of the running React Three Fiber application:
  - 3D canvas loads `wine_data.bin` in $< 50\text{ ms}$ with 0 console errors.
  - Inverted Fibonacci conical spiral dynamically adapts to $k^*$ clusters.
  - Hovering individual nodes renders 3D Quadratic Bezier splines to top-5 sensory twins.
  - Left HUD cluster selection and `Ctrl + Click` in 3D trigger camera focus and open `ClusterDetailsDrawer` with radar chart.
  - Normal click in 3D opens `WineDetailsDrawer` with aroma badges and budget dupes.
- Regular git commits with clear, informative commit messages.

---

## Acceptance Criteria

### Automated Verification
- [ ] `pytest` passes 100% of pipeline tests, validating binary contract ($5,718,788$ bytes), 4-byte alignment, 0 self-loops, and cluster viability ($\ge 1,000$ wines, $\le 60\%$).
- [ ] Substring verification confirms 0% hallucination rate on extracted aromas (`evidence_quote.lower() in review.lower()`).
- [ ] Reviewer independence verified: Normalized Mutual Information (NMI) between `cluster_id` and `taster_name` is $< 0.12$.
- [ ] `npm run build` succeeds cleanly in `frontend/` with 0 errors.

### Visual & Interactive Verification (Agent-as-Judge)
- [ ] The Vite dev server runs at `http://localhost:5173/` and mounts the 3D WebGL scene with 0 console errors.
- [ ] Web Worker successfully parses `wine_data.bin` in $< 50\text{ ms}$ with zero frame drops.
- [ ] The Fibonacci conical grape layout cleanly separates the $k^*$ clusters in 3D space.
- [ ] Hovering over a wine node highlights its top-5 sensory twins with smooth 3D Bezier splines.
- [ ] `Ctrl + Click` in 3D and clicking clusters in the left HUD trigger camera focus and open `ClusterDetailsDrawer`.
- [ ] Normal click in 3D selects an individual wine and opens `WineDetailsDrawer` with verified aroma badges and budget dupes.
