# Project: Wine Review 3D WebGL Data Visualization Dashboard (Gen 6 Upgraded Sensory ML Pipeline)

## Architecture
- **Upgraded Data Pipeline**: Python 3.13 (`data_pipeline/`), ingesting `data/raw/winemag-data-130k-v2.csv` (129,971 records).
  - **R1: Grounded LLM Sensory Distillation**: Local Ollama (`llama3:8b`), greedy decoding ($T=0.0$), Pydantic schemas (`ExtractedAroma`, `WineSensoryExtraction`), deterministic Python quote validation (`assert quote.lower() in review.lower()`), SQLite/JSONL cache, varietal fallback.
  - **R2: Canonical Projection & Bi-Encoder Embeddings**: Canonical reviewer-neutral string builder (`Varietal: {variety}. Aromas: {aromas_str}. Palate: {structure_str}.`), dense vector embeddings with `BAAI/bge-small-en-v1.5` (strictly 384D), L2 normalization onto unit cosine hypersphere.
  - **R3: Single-Pass Global Organic Clustering**: Clustering on 384D manifold without artificial caps or tier walls; dynamic $k \in [8, 16]$ discovery via composite metric ($0.35 CH + 0.35 DB + 0.30 Sil$); viability guardrails ($\ge 1,000$ wines, $\le 60\%$ max share); sensory-only sommelier titles from centroid profiles.
  - **R4: Intra-Cluster 3D Topography & Nearest Neighbors**: Local 3D UMAP micro coordinates per cluster centered at $(0,0,0)$ within $\|r\|_2 \le 0.95$; PyNNDescent cosine $(N, 5)$ `uint32` nearest neighbors with strictly 0 self-loops.
  - **R5: Zero-Parse Binary Serialization & Metadata**: 64-byte header, 4-byte aligned columnar layouts, exact byte size invariant $64 + 44N = 5,718,788$ bytes for $N=129,971$ (and 22,064 bytes for pilot $N=500$); companion `wine_meta.json` with verified aroma tags, structure, and sensory cluster titles.
- **Frontend**: Vite + React 19 + TypeScript (`frontend/`), React Three Fiber (R3F), Drei, `three-mesh-bvh`, Tailwind CSS, `shadcn/ui`.
  - Web Worker zero-copy ArrayBuffer loader loading $5,718,788$-byte binary in $< 50\text{ ms}$.
  - Single `THREE.InstancedMesh` rendering 130,000 instances dynamically adapted to $k^*$ clusters along Fibonacci Conical Spiral.
  - Sub-millisecond CPU raycasting via `three-mesh-bvh` rendering 3D Quadratic Bezier splines to top-5 sensory twins.
  - Floating `shadcn/ui` control HUD with sliders, region selector, `ClusterDetailsDrawer` (radar chart), and `WineDetailsDrawer` (verified aromas & budget dupes).
- **Testing & Verification**:
  - Python automated pytest suite: binary contract, 4-byte alignment, 0 self-loops, cluster viability, reviewer independence $NMI(\text{Cluster}, \text{Taster}) < 0.12$, 100% exact substring quote match.
  - Frontend typecheck and build validation (`npm run build` with 0 errors).
  - Visual agent-as-judge inspection of running R3F application at `http://localhost:5173/`.

## Code Layout
```
c:\wine_review_dataviz\
├── data\
│   └── raw\
│       └── winemag-data-130k-v2.csv
├── data_pipeline\
│   ├── __init__.py
│   ├── config.py
│   ├── schemas.py                 # Pydantic schemas (ExtractedAroma, WineSensoryExtraction)
│   ├── distill.py                 # Grounded LLM distillation, Ollama API, quote validation, cache
│   ├── ingest.py                  # Raw CSV loading, price imputation, data cleaning
│   ├── lexicon.py                 # Classical aroma wheel fallback lexicon
│   ├── embedding.py               # Canonical prompt builder, BAAI/bge-small-en-v1.5 embedding
│   ├── clustering.py              # Dynamic k in [8, 16], composite score, viability guardrails, sensory titles
│   ├── umap_model.py              # Intra-cluster 3D UMAP, ||r|| <= 0.95 unit sphere
│   ├── neighbors.py               # PyNNDescent cosine (N, 5) uint32, 0 self-loops
│   ├── export_bin.py              # 64-byte header, 4-byte aligned columnar buffer, wine_meta.json
│   ├── main.py                    # Master CLI orchestrator with LLM distillation flags
│   └── cache\
│       └── distill_cache.jsonl    # Resumable distillation cache
├── tests\
│   ├── test_schemas_and_distill.py # New: Pydantic schemas, Ollama client, quote verification
│   ├── test_sensory_pipeline.py    # New: Canonical builder, NMI reviewer independence, viability
│   ├── test_ingest.py
│   ├── test_lexicon.py
│   ├── test_clustering.py
│   ├── test_umap.py
│   ├── test_neighbors.py
│   └── test_binary_contract.py
├── frontend\
│   ├── public\
│   │   ├── wine_data.bin          # 5,718,788 bytes
│   │   └── wine_meta.json
│   ├── src\
│   └── package.json
└── docs\
    └── FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md
```

## Feature Inventory
| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| 1 | CSV Review Ingestion & Sanitization | Reads 129,971 rows, imputes missing prices with variety median, sanitizes text | M1 | Survey |
| 2 | UC Davis Aroma Wheel Bi-gram Filter | Matches descriptions against hardcoded sommelier aroma bi-gram lexicon | M1 | Survey |
| 3 | Dynamic Macro Clustering ($k$) | Dynamically evaluates $k \in [8, 20]$ using Silhouette/CH/DB metrics | M1 | Survey |
| 4 | TF-IDF Cluster Auto-Labeling | Auto-labels macro clusters with top characteristic aroma terms | M1 | Survey |
| 5 | Dense Vector Embedding | Produces dense semantic embeddings from wine descriptions and aroma tokens | M2 | Survey |
| 6 | Intra-Cluster 3D UMAP Reduction | Reduces embeddings to $(x, y, z)$ within unit sphere $\|r\| \le 1.0$ per cluster | M2 | Survey |
| 7 | Sensory Twins (Top 5 Neighbors) | Computes top 5 cosine nearest neighbors, eliminating self-loops and duplicates | M2 | Survey |
| 8 | Zero-Parse `.bin` Buffer Serialization | Exports 4-byte aligned binary buffer with 64-byte header and Uint32Array neighbors | M2 | Survey |
| 9 | JSON Metadata Serialization | Exports companion JSON with lookup tables for wineries, varieties, titles, aromas | M2 | Survey |
| 10 | R3F Scene & InstancedMesh | Single `THREE.InstancedMesh` rendering 130k nodes at 60 FPS in 1 draw call | M3 | Survey |
| 11 | Web Worker Binary Loader | Loads `.bin` payload via Web Worker with zero-copy Transferable ArrayBuffer | M3 | Survey |
| 12 | Conical Grape Bunch Geometry | Positions clusters via Fibonacci Conical Spiral and instances via cluster offsets | M3 | Survey |
| 13 | Grape Boundary Spheres (Fresnel) | Renders translucent boundary spheres around cluster centers with Fresnel shader | M3 | Survey |
| 14 | Emissive Bloom on 92+ Wines | Selective emissive glow on wines scoring $\ge 92$ points | M3 | Survey |
| 15 | Fast BVH Hover Detection | Two-phase cluster culling + `three-mesh-bvh` hover raycasting in $<0.1$ ms | M4 | Survey |
| 16 | Dynamic 3D Bezier Splines | Outward-arched Quadratic Bezier splines connecting hovered node to 5 neighbors | M4 | Survey |
| 17 | shadcn/ui Dashboard Controls | Floating HUD with dual price/score sliders, region/cluster dropdown, detail drawer | M4 | Survey |
| 18 | Vertex Shader GPU Filtering | Real-time uniform filtering scales excluded nodes to 0 without CPU recomputation | M4 | Survey |
| 19 | Sensory Twin & Budget Dupe Drawer | Slide-out drawer displaying wine notes, aroma tags, and cheaper sensory twins | M4 | Survey |
| 20 | Automated Pipeline Contract Tests | Comprehensive `pytest` suite for schema, byte alignment, and data shapes | E2E & M5 | Survey |
| 21 | TypeScript & Vite E2E Verification | Automated build verification (`npm run build`) and visual agent-as-judge check | E2E & M5 | Survey |
| 22 | Grounded Pydantic Sensory Schemas | Pydantic models `ExtractedAroma`, `WineSensoryExtraction` with strict enums | G6-M1 | Gen 6 Survey |
| 23 | Local Ollama Batch Distillation | `llama3:8b` extraction via HTTP API with greedy decoding ($T=0.0$) and JSON format | G6-M1 | Gen 6 Survey |
| 24 | Deterministic Quote Verification | Python validation `assert quote.lower() in review.lower()` guaranteeing 0% hallucination | G6-M1 | Gen 6 Survey |
| 25 | Resumable SQLite/JSONL Cache | Checkpointed cache (`data_pipeline/cache/distill_cache.jsonl`) with review hash key | G6-M1 | Gen 6 Survey |
| 26 | Varietal Baseline Fallback | Fallback for non-evaluative/aroma-less reviews (~7.8%) to generic varietal style | G6-M1 | Gen 6 Survey |
| 27 | Canonical Sensory String Builder | Standardized prompt template `Varietal: ... Aromas: ... Palate: ...` stripping critic prose | G6-M1 | Gen 6 Survey |
| 28 | Bi-Encoder 384D Embeddings & L2 Norm | `BAAI/bge-small-en-v1.5` embeddings, strictly 384D, normalized to $\|E\|_2 = 1.0$ | G6-M1 | Gen 6 Survey |
| 29 | Single-Pass Global Organic Clustering | Single global pass on 384D manifold without artificial caps or tier walls | G6-M2 | Gen 6 Survey |
| 30 | Dynamic $k \in [8, 16]$ Discovery | Composite scoring: $0.35 CH + 0.35 DB + 0.30 Sil$ (5,000 samples) | G6-M1 | Gen 6 Survey |
| 31 | Cluster Viability Guardrails | Enforce $\min(N_c) \ge 1,000$ wines and $\max(N_c / N) \le 60.0\%$ | G6-M2 | Gen 6 Survey |
| 32 | Sensory-Only Sommelier Titles | Titles synthesized from centroid tasting profiles without generic style tags | G6-M1 | Gen 6 Survey |
| 33 | Intra-Cluster 3D UMAP & PyNNDescent | 3D micro coordinates ($\|r\| \le 0.95$) and $(N, 5)$ uint32 neighbors with 0 self-loops | G6-M2 | Gen 6 Survey |
| 34 | Binary & Metadata Serialization | Exact size $64 + 44N = 5,718,788$ bytes, 4-byte aligned, sensory `wine_meta.json` | G6-M2 | Gen 6 Survey |
| 35 | Stage 1 Pilot Validation (500 samples) | End-to-end execution on 500 samples validating speed, quotes, and binary export | G6-M1 | Gen 6 Survey |
| 36 | Stage 2 Full Dataset Execution | 129,971 records offline execution with checkpoint resume and binary emission | G6-M2 | Gen 6 Survey |
| 37 | Automated Sensory Verification Suite | Pytest suite: 100% quote match, NMI $< 0.12$, viability, 0 self-loops | G6-M3 | Gen 6 Survey |
| 38 | Frontend Integration & Visual Verification | Vite dev server mount, dynamic conical spiral, Bezier splines, 0 console errors | G6-M3 | Gen 6 Survey |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| G6-M1 | Stage 1 Pilot Validation & Pipeline Core | Features 22-28, 30, 32, 35: Install dependencies (`pydantic`, `sentence-transformers`), implement `schemas.py`, `distill.py`, `embedding.py`, `clustering.py` ($k \in [8, 16]$), CLI flags, and execute 500-sample pilot | None | DONE |
| G6-M2 | Full Dataset Pipeline Execution | Features 29, 31, 33, 34, 36: Full offline run for 129,971 records, global organic clustering, UMAP, PyNNDescent, binary export ($5,718,788$ bytes) and metadata export | G6-M1 | DONE |
| G6-M3 | Comprehensive E2E Testing & Visual Verification | Features 37, 38: Pytest sensory invariants (quote match 100%, NMI $< 0.12$, viability $\ge 1000$ and $\le 60\%$, 0 self-loops), `npm run build`, and visual verification | G6-M2 | DONE |

## Interface Contracts

### Grounded Distillation ↔ Canonical Embedding
- Distillation output: `WineSensoryExtraction`
  - `aromas`: `List[ExtractedAroma]` with verified `evidence_quote`
  - `acidity`, `tannins`, `body`: `"low" | "medium" | "high" | "not_mentioned"`
  - `oak`: `"present" | "absent" | "not_mentioned"`
- Canonical prompt string:
  - If empty aromas and body `"not_mentioned"`: `"Wine style: {variety}. Profile: balanced everyday wine with neutral fruit."`
  - Else: `"Varietal: {variety}. Aromas: {aromas_str}. Palate: {structure_str}."`
- Embedding vector: `(N, 384)` float32 array, L2-normalized: $\|E_i\|_2 = 1.0$.

### Dynamic Clustering ↔ Binary Export & Metadata
- Candidate $k \in [8, 16]$ evaluated with composite metric:
  $\text{Score}(k) = 0.35 \cdot \tilde{z}_{CH}(k) + 0.35 \cdot \tilde{z}_{DB}(k) + 0.30 \cdot \tilde{z}_{Sil}(k)$
- Guardrails: $\min(N_c) \ge 1,000$, $\max(N_c / N) \le 60.0\%$.
- Header cluster count: $k^* \in [8, 16]$.

### Binary Layout Contract
- Exact size: $64 + 44N$ bytes ($5,718,788$ bytes for $N=129,971$; $22,064$ bytes for $N=500$).
- Header: 64 bytes, Magic `0x454E4957`, Version `1`.
- Columnar sections: Positions (Float32Array[3N]), Scores (Float32Array[N]), Prices (Float32Array[N]), Clusters (Uint16Array[N]), Regions (Uint16Array[N]), Neighbors (Uint32Array[5N]).
- Section offsets strictly 4-byte aligned.
- Neighbors: uint32, strictly 0 self-loops ($n_{i,m} \ne i$), strictly distinct.
