# Specification & Interface Contract Report: 3D WebGL Wine Review DataViz

**Author**: Survey Spec Miner 3 (`teamwork_preview_spec_miner`)  
**Target Milestone**: Survey / Architecture Definition  
**Date**: 2026-10-06  
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\spec_miner_survey_3`  
**Authoritative References**: `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md`, `docs/CONCEPT.md`, `docs/IMPLEMENTATION_PLAN.md`, `RULES.md`

---

## Executive Summary

This report establishes the authoritative specification, interface contracts, binary payload layout, 3D conical geometry formulas, and verification test specifications for the Wine Review 3D WebGL Data Visualization Dashboard. The project ingests ~130,000 wine reviews from `winemag-data-130k-v2.csv`, extracts sensory bi-grams via a standardized wine aroma lexicon, computes semantic embeddings, dynamically evaluates macro clusters ($k$), maps micro coordinates via UMAP, precomputes a 5-neighbor sensory twin graph, and exports an ultra-compact zero-parse binary `.bin` buffer. The frontend visualizes the dataset as an organic "grape bunch" inverted cone using a single React Three Fiber `InstancedMesh`, `three-mesh-bvh` CPU raycasting, dynamic 3D Bezier splines, and a `shadcn/ui` control overlay.

---

## Features Discovered

| # | Category | Feature | Description | Inputs | Outputs | Error Behavior | Discovered Via |
|---|----------|---------|-------------|--------|---------|----------------|----------------|
| 1 | R1: Data Ingestion | CSV Review Ingestion & Sanitization | Reads `winemag-data-130k-v2.csv` (129,971 rows), cleans text, handles null prices (8,996 rows) and deduplicates text. | Raw CSV path, imputation/filter flag | Cleaned `pd.DataFrame` with normalized fields | Fails gracefully if CSV is missing or required columns are absent | `ORIGINAL_REQUEST.md` § R1, `CONCEPT.md` § Phase 1 |
| 2 | R1: NLP & Lexicon | UC Davis Aroma Wheel Bi-gram Filter | Filters review descriptions against a hardcoded sommelier aroma lexicon to extract sensory bi-grams and flavor profiles. | Wine review text string, hardcoded aroma vocabulary | List/set of matched aroma bi-grams per wine | Empty token list fallback for reviews without matching lexicon terms | `ORIGINAL_REQUEST.md` § R1, `IMPLEMENTATION_PLAN.md` § 1 |
| 3 | R1: Semantic Embedding | Dense Vector Embedding | Converts wine text and sensory tokens into dense 384D semantic embeddings using `all-MiniLM-L6-v2` or fast SVD fallback. | Cleaned review texts / aroma tokens | Dense float matrix $(N, 384)$ | Logs warning and falls back to TF-IDF+SVD if PyTorch/Transformer model fails to load | `CONCEPT.md` § Phase 1, `IMPLEMENTATION_PLAN.md` § 1 |
| 4 | R1: Clustering | Dynamic Macro Clustering ($k$) | Dynamically evaluates optimal number of macro clusters ($k \in [8, 20]$) using Silhouette / Davies-Bouldin / Calinski-Harabasz metrics. | 384D embedding matrix $(N, 384)$ | Optimal cluster count $k$, cluster labels $\in [0, k-1]$ | Fallback to default $k=14$ if metric curve is monotonic or degenerate | `ORIGINAL_REQUEST.md` § R1, `IMPLEMENTATION_PLAN.md` § 2 |
| 5 | R1: Cluster Profiling | TF-IDF Cluster Auto-Labeling | Computes top distinguishing aroma keywords per cluster using TF-IDF to assign human-readable sommelier family labels. | Cluster assignments, aggregated review texts | Map of `cluster_id` $\to$ name, top aroma descriptors | Fallback to generic names ("Cluster 0", etc.) if vocabulary is sparse | `CONCEPT.md` § Phase 2 |
| 6 | R1: Topography | Intra-Cluster 3D UMAP Reduction | Reduces high-dimensional vectors to 3D internal coordinates $(x, y, z)$ bounded within a unit sphere ($r \le 1.0$). | High-D embedding vectors per cluster or global | $(N, 3)$ Float32 matrix bounded in $[-1, 1]$ | Clip/normalize outliers if UMAP produces coordinates with $\|r\| > 1.0$ | `ORIGINAL_REQUEST.md` § R1, `CONCEPT.md` § Phase 2 |
| 7 | R1: Graph Precomp | Sensory Twins (Top 5 Neighbors) | Computes top 5 nearest neighbors using Cosine Distance over semantic embeddings for each wine review. | 384D embeddings matrix | $(N, 5)$ Uint32 neighbor index matrix | Filters out self-loops ($n_{i,m} \neq i$) and duplicate neighbor indices | `ORIGINAL_REQUEST.md` § R1, `IMPLEMENTATION_PLAN.md` § 2 |
| 8 | R1: Binary Export | Zero-Parse `.bin` Buffer Serialization | Packages coordinates, scores, prices, cluster IDs, region IDs, and neighbor indices into a 4-byte aligned binary buffer. | Processed numpy arrays $(N, 3)$, $(N,)$, $(N, 5)$ | Binary file `wine_data.bin` (~5.4 MB for 130k) | Raises assertion error if byte offsets or alignments violate schema | `ORIGINAL_REQUEST.md` § R1, `DISPATCH.md` § 2 |
| 9 | R1: Metadata Export | JSON Metadata Serialization | Exports string lookup tables (titles, wineries, varieties, provinces, cluster labels, price ranges) as JSON. | Processed dataframe categorical columns | `wine_meta.json` lookup tables | Handles null/empty strings with "Unknown" placeholder | `IMPLEMENTATION_PLAN.md` § 2, Architecture Analysis |
| 10 | R2: WebGL Engine | R3F Scene & InstancedMesh | Renders 130,000 wine nodes in a single WebGL draw call using `THREE.InstancedMesh` with custom instance attributes. | `.bin` TypedArrays via Web Worker | Interactive 3D scene at 60 FPS | Falls back to lower point-cloud geometry if GPU memory is constrained | `ORIGINAL_REQUEST.md` § R2, `CONCEPT.md` § Phase 3 |
| 11 | R2: Data Streaming | Web Worker Binary Loader | Loads `.bin` payload off the main UI thread via `fetch` as `ArrayBuffer` and returns zero-copy typed arrays. | URL to `wine_data.bin` | Direct TypedArray views (`Float32Array`, `Uint16Array`, `Uint32Array`) | Emits error event to UI if buffer magic number or length is invalid | `ORIGINAL_REQUEST.md` § R2, `IMPLEMENTATION_PLAN.md` § 2 |
| 12 | R2: 3D Topography | Conical Grape Bunch Geometry | Arranges $k$ macro cluster centers in an inverted cone (grape bunch) using a Fibonacci Conical Spiral and positions nodes. | Cluster count $k$, cluster IDs, intra-UMAP coords | World 3D positions $\vec{P}_i$ for 130k instances | Bounds checking prevents cluster overlaps or negative radii | `ORIGINAL_REQUEST.md` § R2, `CONCEPT.md` § Phase 3 |
| 13 | R2: Macro Shaders | Grape Boundary Spheres (Fresnel) | Renders semi-transparent macro boundary spheres around cluster centers with a Fresnel rim glow shader. | Cluster center coordinates, cluster radius | Translucent grape skins defining macro boundaries | Disables depth write to prevent sorting artifacts with instanced nodes | `CONCEPT.md` § Phase 3, `IMPLEMENTATION_PLAN.md` § 3 |
| 14 | R2: Post-Processing | Emissive Bloom on 92+ Wines | Applies UnrealBloomPass / selective bloom so that elite wines (points $\ge 92$) visually glow in 3D space. | Wine score attribute `aScore` | Glowing halos on top-tier wines | Graceful degradation if post-processing WebGL extensions are unavailable | `CONCEPT.md` § Phase 3, `IMPLEMENTATION_PLAN.md` § 3 |
| 15 | R2: Spatial Raycast | Fast BVH Hover Detection | Accelerates pointer raycasting over 130k instances using `three-mesh-bvh` to achieve sub-millisecond instance queries. | Mouse pointer screen coordinates $(x, y)$ | Hovered instance ID $i \in [0, N-1]$ | Returns null if raycast misses all instances; no lag or frame drops | `ORIGINAL_REQUEST.md` § R2, `IMPLEMENTATION_PLAN.md` § 4 |
| 16 | R2: 3D Splines | Dynamic 3D Bezier Splines | Draws 5 quadratic Bezier splines from the hovered wine node to its 5 sensory twin neighbors, arched outward from the cone. | Hovered instance ID, neighbor indices, positions | 5 dynamic 3D spline lines with glowing material | Instantly removes splines when pointer leaves node | `ORIGINAL_REQUEST.md` § R2, `CONCEPT.md` § Phase 4 |
| 17 | R2: UI Overlay | shadcn/ui Dashboard Controls | Floating overlay providing dual score/price sliders, region dropdown, cluster toggles, and review details drawer. | User input slider/select events | Reactive filter states and camera focus triggers | Controls remain accessible and non-blocking over WebGL canvas | `ORIGINAL_REQUEST.md` § R2, `IMPLEMENTATION_PLAN.md` § 4 |
| 18 | R2: GPU Filtering | Vertex Shader Uniform Thresholding | Filters nodes in real time by passing slider thresholds to vertex shader uniforms, shrinking excluded nodes to scale 0. | Score range [min, max], Price range [min, max] | Instantaneous visual filtering without CPU array rebuilding | Clamps slider values within dataset boundaries | `CONCEPT.md` § Phase 4, `IMPLEMENTATION_PLAN.md` § 4 |
| 19 | R2: Wine Drawer | Sensory Twin & Budget Dupe Drawer | Slide-out drawer displaying full review details, score, price, aroma tags, and cheaper sensory twins ("budget dupes"). | Clicked instance ID, metadata JSON | Interactive card with wine info & linked neighbor cards | Fallback message if metadata for clicked node is incomplete | `CONCEPT.md` § Phase 4 |
| 20 | R3: Python Tests | Automated Pipeline Contract Tests | Comprehensive `pytest` test suite verifying CSV loading, lexicon matching, clustering, UMAP shapes, and `.bin` format. | Python test runners (`pytest`) | Test execution reports & assertion validations | Non-zero exit code on failure, halts CI/build pipeline | `ORIGINAL_REQUEST.md` § R3 & Acceptance Criteria |
| 21 | R3: Frontend Tests | TypeScript & Vite E2E Verification | Automated build validation ensuring TypeScript compiles without errors and Vite bundles without warnings. | `npm run build` | Verified production bundle in `/dist` | Fails build if types, imports, or configs are broken | `ORIGINAL_REQUEST.md` § Acceptance Criteria |

---

## Edge Cases

| # | Feature | Input | Observed / Required Behavior |
|---|---------|-------|-------------------------------|
| 1 | Data Ingestion | Missing price rows (8,996 rows in raw CSV) | Do not drop or crash: impute with variety/province median price or filter cleanly during pipeline execution; store valid float in binary. |
| 2 | Data Ingestion | Duplicate review descriptions (10,016 duplicate rows) | Deduplicate descriptions to avoid duplicate identical vectors, or preserve with distinct wine IDs if vintages/wineries differ. |
| 3 | Aroma Filtering | Reviews with zero aroma lexicon matches | Assign uniform neutral aroma weights; embedding relies on full sentence transformer rather than failing on empty bi-gram tokens. |
| 4 | Neighbor Graph | Neighbor index values when $N > 65,535$ ($N \approx 130,000$) | Must use `Uint32Array` (4 bytes); `Uint16Array` would overflow at 65,535 causing incorrect wrap-around to wrong wines! |
| 5 | Neighbor Graph | Self-loops in nearest neighbors | Nearest neighbors search must query $k+1=6$ candidates and strip index 0 (self-match) so that $n_{i,m} \neq i$ strictly holds. |
| 6 | Neighbor Graph | Identical embeddings yielding duplicate neighbors | Deduplicate top neighbor candidates to guarantee all 5 neighbor indices for wine $i$ are mutually distinct. |
| 7 | Binary Alignment | Unaligned byte offsets in `.bin` buffer | All offsets for TypedArray views (`Float32Array`, `Uint32Array`) must be exact multiples of 4 bytes; pad header and sections if necessary. |
| 8 | Conical Layout | Dynamic cluster count $k$ changing between runs | Mathematical Fibonacci spiral on cone automatically handles any $k \in [8, 30]$ without hardcoded manual tier counts. |
| 9 | Bezier Splines | Nodes on opposite sides of the cone | Quadratic Bezier control point must arch radially outward from cone center axis to prevent lines from passing through the dense cone core. |
| 10 | GPU Filtering | Extreme price outliers (e.g., wine price = $3,300) | Dual price slider must support logarithmic or clamped scaling so typical wines ($10–$100) have fine-grained slider control. |
| 11 | Instanced Mesh | Frustum culling with dynamic bounding sphere | Set `instancedMesh.boundingSphere` to encapsulate the entire inverted cone envelope to prevent premature culling on camera rotate. |
| 12 | Raycasting | Fast mouse movement over 130k instances | Debounce / throttle hover event to requestAnimationFrame, avoiding redundant Bezier geometry rebuilds on every mousemove. |

---

## Detailed Specifications

### 1. Requirements & Acceptance Criteria Breakdown

#### R1: Python Data Pipeline
1. **Input File**: `data/raw/winemag-data-130k-v2.csv` (129,971 records, ~52.9 MB).
2. **Lexicon Filtering**: Hardcoded Python module defining the UC Davis Wine Aroma Wheel hierarchy:
   - Primary categories: Fruity (Citrus, Berry, Tree Fruit, Tropical, Dried), Floral, Spicy, Vegetative, Nutty, Caramel, Earthy.
   - N-gram matching: Bi-grams such as `["black cherry", "green apple", "french oak", "meyer lemon", "cassis berry", "dark plum", "white pepper", "crushed gravel", "vanilla bean", "cigar box", "dried herb", "baking spice", "orange blossom", "wet stone"]`.
3. **Embeddings**: Dense 384-dimensional representation (`all-MiniLM-L6-v2`) or optimized TF-IDF + TruncatedSVD dimensionality reduction.
4. **Dynamic Clustering ($k$)**: Evaluated over $k \in [8, 20]$ using Silhouette Score / Calinski-Harabasz / Davies-Bouldin metrics; automatically finds the elbow/peak. Auto-labels clusters using TF-IDF feature importance.
5. **Dimensionality Reduction**: 3D UMAP coordinates $(x, y, z)$ normalized to a unit sphere ($r \le 1.0$) per cluster.
6. **Nearest Neighbor Graph**: Top 5 sensory twins per wine computed via Cosine distance over embeddings, storing indices in global $[0, N-1]$ coordinate space.
7. **Export**: Custom zero-parse binary `.bin` file (`wine_data.bin`) and companion metadata JSON (`wine_meta.json`).

#### R2: WebGL Frontend
1. **Framework**: React 18/19, Vite, TypeScript, React Three Fiber (R3F), Drei, Tailwind CSS, `shadcn/ui`.
2. **Binary Loader**: Web Worker reading `ArrayBuffer` via `fetch()`, zero-copy transfer of typed arrays to main thread.
3. **Rendering**: Single `THREE.InstancedMesh` rendering 130,000 instances in 1 draw call.
4. **Conical Layout**: Macro clusters organized into an inverted cone shape (tapered grape bunch).
5. **Shaders**:
   - Custom instance vertex shader for coordinates: $\vec{P} = \vec{C}_{\text{cluster}} + \mathbf{R} \cdot \vec{U}_{\text{intra}}$.
   - GPU uniform filtering: instantly hides/scales nodes outside slider bounds without JS overhead.
   - Semi-transparent Fresnel boundary spheres at cluster centers.
   - Selective emissive bloom for wines scoring 92+ points.
6. **Interaction**:
   - Sub-millisecond CPU raycasting via `three-mesh-bvh`.
   - On hover: render 5 dynamic 3D Bezier splines connecting to sensory twin neighbors.
   - On click: slide out `shadcn/ui` drawer showing wine details, sommelier aroma tags, and budget dupes.

#### R3: Version Control & Testing
1. **Git Disciplines**: Clean atomic commits with clear messages; large binary and raw files excluded from git.
2. **Python Automated Verification**: `pytest` validates CSV ingestion, aroma lexicon filtering, clustering, UMAP shapes, neighbor validity, and `.bin` binary schema contract.
3. **Frontend Automated Verification**: `npm run build` succeeds with zero TypeScript or Vite errors.
4. **Visual Verification (Agent-as-Judge)**: Dev server launches, 3D canvas mounts without console errors, 130k instanced mesh renders at 60 FPS in an inverted cone shape, and `shadcn/ui` sliders/region controls are fully interactive.

---

### 2. Binary Interface Contract (.bin Buffer Specification)

The binary payload is designed for **zero-parse, zero-allocation, instant TypedArray binding** in WebGL. The file structure consists of a 64-byte Header followed by contiguous typed array blocks.

#### Global Header Schema (Fixed 64 Bytes)

| Byte Offset | Type | Field Name | Description | Example / Value |
|-------------|------|------------|-------------|-----------------|
| `0x00` (0) | `uint32` | `magic` | Magic identifier ASCII `WINE` | `0x454E4957` |
| `0x04` (4) | `uint32` | `version` | Payload schema version | `1` |
| `0x08` (8) | `uint32` | `record_count` | Number of wine records ($N$) | `129971` |
| `0x0C` (12) | `uint32` | `cluster_count` | Number of macro clusters ($k$) | `14` |
| `0x10` (16) | `uint32` | `k_neighbors` | Precomputed neighbors per node | `5` |
| `0x14` (20) | `uint32` | `flags` | Bitflags (e.g. 0x01: coordinates global) | `0` |
| `0x18` (24) | `uint32` | `offset_positions` | Byte offset of Positions array | `64` |
| `0x1C` (28) | `uint32` | `offset_scores` | Byte offset of Scores array | `64 + 12*N` |
| `0x20` (32) | `uint32` | `offset_prices` | Byte offset of Prices array | `64 + 16*N` |
| `0x24` (36) | `uint32` | `offset_clusters` | Byte offset of Cluster IDs array | `64 + 20*N` |
| `0x28` (40) | `uint32` | `offset_regions` | Byte offset of Region IDs array | `64 + 22*N` |
| `0x2C` (44) | `uint32` | `offset_neighbors` | Byte offset of Top 5 Neighbors array | `64 + 24*N` |
| `0x30..0x3F` | `uint32[4]` | `reserved` | Reserved for future expansion | Zero-filled |

#### Section Layout & Alignment (All Offsets 4-Byte Aligned)

| Section | Target TypedArray | Element Type | Elements per Record | Total Elements | Bytes per Element | Total Section Bytes |
|---------|-------------------|--------------|---------------------|----------------|-------------------|---------------------|
| Positions | `Float32Array` | `float32` (x, y, z) | 3 | $3N$ | 4 | $12N$ |
| Scores | `Float32Array` | `float32` (points) | 1 | $N$ | 4 | $4N$ |
| Prices | `Float32Array` | `float32` (USD) | 1 | $N$ | 4 | $4N$ |
| Cluster IDs | `Uint16Array` | `uint16` (0 to $k-1$) | 1 | $N$ | 2 | $2N$ |
| Region IDs | `Uint16Array` | `uint16` (0 to $R-1$) | 1 | $N$ | 2 | $2N$ |
| Neighbors | `Uint32Array` | `uint32` (wine index) | 5 | $5N$ | 4 | $20N$ |

*Note on Alignment*: Notice that $12N$, $4N$, $4N$, $2N$, $2N$, and $20N$ sum to $44N$. Because $12N+4N+4N+2N+2N = 24N$, which is divisible by 4, the Neighbors section (`Uint32Array`) is **guaranteed to be 4-byte aligned** regardless of whether $N$ is even or odd!

#### Total File Size Calculation
For $N = 130,000$:
$$\text{Total Bytes} = 64 + 44 \times 130,000 = 5,720,064 \text{ bytes} \approx 5.45 \text{ MB}$$
- Raw file size: **~5.45 MB**
- Gzipped transmission size: **~2.4 MB**
- Loading time over network: **< 150 ms**
- Web Worker parse time: **< 1 ms** (direct TypedArray constructor over buffer)

#### Companion Metadata Schema (`wine_meta.json`)
The string data required for UI cards, tooltips, and dropdowns is cleanly decoupled into a companion JSON file:
```json
{
  "version": 1,
  "record_count": 129971,
  "cluster_count": 14,
  "clusters": [
    {
      "id": 0,
      "name": "Bold Tannic Reds",
      "grape_variety_dominant": "Cabernet Sauvignon",
      "aromas_top": ["blackberry", "cassis", "cigar box", "french oak"],
      "avg_points": 89.4,
      "avg_price": 42.5,
      "count": 18450
    }
  ],
  "regions": [
    { "id": 0, "country": "US", "province": "California", "region_1": "Napa Valley" },
    { "id": 1, "country": "France", "province": "Bordeaux", "region_1": "Pauillac" }
  ],
  "wines": [
    {
      "id": 0,
      "title": "Nicosia 2013 Vulkà Bianco (Etna)",
      "winery": "Nicosia",
      "variety": "White Blend",
      "points": 87,
      "price": 18.0,
      "cluster_id": 3,
      "region_id": 42,
      "description": "Aromas include tropical fruit, broom, brimstone...",
      "aroma_tags": ["tropical fruit", "citrus", "dried herb"]
    }
  ]
}
```

---

### 3. Inverted Cone Geometry & Neighbor Graph Specification

#### Mathematical Inverted Cone Model (Grape Bunch Silhouette)
The macro clusters form a tapered grape bunch with apex pointing downwards and broad base at the top.

**Conical Envelope Parameters**:
- Total height along vertical axis: $H_{\text{cone}} = 200.0$
- Top base radius: $R_{\text{top}} = 85.0$
- Bottom apex radius: $R_{\text{bottom}} = 12.0$
- Vertical range: $Y \in [-H_{\text{cone}}/2, +H_{\text{cone}}/2] = [-100.0, +100.0]$

**Cluster Center Layout (Generalized Fibonacci Conical Spiral)**:
For each cluster $c \in \{0, 1, \dots, k - 1\}$:
1. Vertical progression:
   $$t_c = \frac{c + 0.5}{k} \in (0, 1)$$
2. Vertical height $Y_c$:
   $$Y_c = -\frac{H_{\text{cone}}}{2} + t_c \cdot H_{\text{cone}}$$
3. Radius at height $Y_c$:
   $$R_c = R_{\text{bottom}} + t_c^{\gamma} \cdot (R_{\text{top}} - R_{\text{bottom}}) \quad (\gamma \approx 0.85 \text{ for convex bunch curvature})$$
4. Golden angle spiral:
   $$\theta_c = c \cdot \pi \cdot (3 - \sqrt{5}) \approx c \cdot 2.399963 \text{ radians} \quad (\approx 137.5077^\circ)$$
5. Macro Cluster Center Coordinates $\vec{C}_c$:
   $$\vec{C}_c = \begin{bmatrix} X_c \\ Y_c \\ Z_c \end{bmatrix} = \begin{bmatrix} R_c \cdot \cos(\theta_c) \\ Y_c \\ R_c \cdot \sin(\theta_c) \end{bmatrix}$$

**Node Position in World Space**:
For each wine review $j$ with cluster ID $c = \text{cluster}(j)$ and intra-cluster UMAP micro coordinates $\vec{U}_j = (u_{j,x}, u_{j,y}, u_{j,z})$ where $\|\vec{U}_j\| \le 1.0$:
$$\vec{P}_j = \vec{C}_c + R_{\text{cluster}} \cdot \vec{U}_j$$
where $R_{\text{cluster}} \approx 24.0$ is the visual radius of each macro grape sphere.

#### 3D Bezier Spline Architecture for Sensory Twins
1. **Neighbor Lookup**:
   When pointer raycast hovers node $i$ at world position $\vec{P}_i$:
   Query indices $[n_{i,0}, n_{i,1}, n_{i,2}, n_{i,3}, n_{i,4}]$ from `neighborIndices.subarray(i * 5, i * 5 + 5)`.
2. **Radial Outward Arching Formula**:
   For each neighbor $m$ with position $\vec{P}_{n_{i,m}}$:
   - Midpoint: $\vec{M}_{im} = \frac{\vec{P}_i + \vec{P}_{n_{i,m}}}{2}$
   - Outward radial vector in XZ plane:
     $$\hat{r} = \frac{(M_{im,x}, 0, M_{im,z})}{\sqrt{M_{im,x}^2 + M_{im,z}^2} + \epsilon}$$
   - Arched Control Point:
     $$\vec{CP}_{im} = \vec{M}_{im} + h_{\text{arch}} \cdot \hat{r} + \Delta y \cdot \hat{j} \quad (h_{\text{arch}} \approx 18.0)$$
   - Quadratic Bezier Spline:
     $$\mathbf{B}(t) = (1-t)^2 \vec{P}_i + 2(1-t)t \vec{CP}_{im} + t^2 \vec{P}_{n_{i,m}}, \quad t \in [0, 1]$$
   - This ensures splines arc gracefully around the perimeter of the grape bunch without clipping through inner cluster centers.

---

### 4. Comprehensive Test Suite Specification

#### Python Pipeline Test Suite (`data-pipeline/tests/`)

| Test File | Test Case | Target Contract / Verification Goal | Assertions |
|-----------|-----------|-------------------------------------|------------|
| `test_ingestion.py` | `test_csv_loading_and_columns` | Raw CSV loads and contains all expected columns | `points`, `price`, `description`, `country` present; $N > 100,000$ |
| `test_ingestion.py` | `test_missing_price_handling` | Ensures missing prices (8,996 rows) are handled without NaN values in output | `df['price'].isna().sum() == 0` |
| `test_aroma_lexicon.py` | `test_lexicon_vocabulary_coverage` | Standard sommelier lexicon covers primary wine aroma wheel categories | Lexicon length $\ge 80$; categories include fruity, floral, oak, herbal, earth |
| `test_aroma_lexicon.py` | `test_bigram_extraction_accuracy` | Review text extracts exact bi-grams from lexicon | Sample text containing "black cherry and french oak" extracts both tokens |
| `test_clustering.py` | `test_dynamic_k_selection` | Optimal $k$ metric evaluation operates within valid bounds | Selected $k \in [8, 20]$; metric curve has local optimum |
| `test_clustering.py` | `test_cluster_assignment_completeness` | Every wine review is assigned a valid cluster ID | Cluster IDs $\in [0, k-1]$; no unassigned or NaN cluster IDs |
| `test_umap.py` | `test_umap_output_dimensions` | UMAP output has 3 dimensions and valid coordinate bounds | Shape is $(N, 3)$; values are finite; $\|r\| \le 1.0$ (or within sphere bounds) |
| `test_neighbors.py` | `test_neighbor_graph_shapes` | Neighbor matrix has exactly 5 neighbors per wine | Shape is $(N, 5)$; dtype is `uint32` |
| `test_neighbors.py` | `test_no_self_loops_or_duplicates` | Ensures wine $i$ is never its own neighbor, and all 5 neighbors are unique | $\forall i, m: n_{i,m} \neq i$; $\text{len}(\text{set}(n_i)) == 5$ |
| `test_binary_contract.py` | `test_header_magic_and_version` | Validates binary header format | Magic is `0x454E4957`; version is `1` |
| `test_binary_contract.py` | `test_byte_offsets_and_alignment` | All section offsets are strictly 4-byte aligned | `offset % 4 == 0` for all header offsets |
| `test_binary_contract.py` | `test_exact_file_size` | Validates payload byte length | File size exactly equals $64 + 44N$ bytes |
| `test_binary_contract.py` | `test_roundtrip_data_fidelity` | Unpacks `.bin` with `numpy.frombuffer` and compares to source | $\max(|pos_{\text{unpacked}} - pos_{\text{orig}}|) < 1e-6$; IDs match exactly |

#### Frontend Verification & E2E Test Suite (`frontend/`)

| Verification Area | Tool / Command | Verification Goal | Success Criteria |
|-------------------|----------------|-------------------|------------------|
| TypeScript Type Check | `tsc -b` | Static typing across all components, hooks, workers | 0 TypeScript compile errors |
| Production Bundle | `npm run build` | Vite production asset packaging | Successful build in `/dist`; zero circular dependency errors |
| Binary Worker Parser | Vitest / Unit Test | Loads `.bin` ArrayBuffer and produces valid typed array views | `positions.length == N * 3`, `neighborIndices.length == N * 5` |
| Conical Geometry | Vitest / Unit Test | Computes cluster coordinates for $k$ clusters | All cluster centers satisfy $Y \in [-100, 100]$, $R \le 85.0$ |
| Canvas Mount | Playwright / Agent-as-Judge | Dev server runs (`npm run dev`) and browser mounts WebGL canvas | WebGL2 context initialized; zero console errors or uncaught exceptions |
| UI Overlay Controls | Playwright / Agent-as-Judge | Checks `shadcn/ui` slider, select, and drawer elements | Dual score/price sliders visible and draggable; region selector populates |
| Hover Raycast & Splines | Agent-as-Judge | Pointer hovers over nodes; BVH raycasts and draws Bezier curves | 5 Bezier splines render on hover; framerate remains steady $\ge 30$ FPS |

---

## Cross-Phase Interface Risks & Mitigation Strategy

1. **Integer Overflow on Neighbor Indices**:
   - *Risk*: `Uint16Array` wraps at 65,535. With $N \approx 130,000$, indices $\ge 65,536$ point to incorrect wines.
   - *Mitigation*: The binary contract strictly mandates `Uint32Array` (4 bytes per neighbor) for the global neighbor table.
2. **TypedArray Memory Alignment Failure**:
   - *Risk*: Instantiating `new Float32Array(buffer, offset)` or `new Uint32Array(buffer, offset)` throws `RangeError: byte offset must be a multiple of 4` if offset is not 4-byte aligned.
   - *Mitigation*: The header is fixed at 64 bytes (multiple of 4), and section sizes ($12N, 4N, 4N, 2N, 2N, 20N$) sum to exact multiples of 4 bytes.
3. **Slow Python Pipeline Execution Time**:
   - *Risk*: Running Transformer embeddings + UMAP on 130k rows can take hours on CPU without optimization.
   - *Mitigation*: Use batch processing with `MiniBatchKMeans`, run UMAP with PCA pre-reduction (384D $\to$ 30D $\to$ 3D), and provide a fast development pipeline option (`--sample 10000` or `--fast-svd`) for rapid test cycles.
4. **React 19 vs R3F / Drei Compatibility**:
   - *Risk*: React 19 is installed in `frontend/package.json`, which can encounter peer dependency warnings with older Three.js wrapper versions.
   - *Mitigation*: Use `@react-three/fiber@^9.8.1` and `@react-three/drei@^10.7.9` (as already tested in `web-app/package.json`), which fully support React 19 without peer dependency conflicts.
