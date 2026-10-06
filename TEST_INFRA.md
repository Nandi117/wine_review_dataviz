# Test Infrastructure & Verification Architecture: 3D WebGL Wine DataViz

**Target Project**: Wine Review 3D WebGL Data Visualization Dashboard  
**Author**: E2E Test Suite Writer (`teamwork_preview_test_writer`)  
**Specification References**: `ORIGINAL_REQUEST.md`, `PROJECT.md`, `spec_report.md`  
**Test Suite Directory**: `c:\wine_review_dataviz\tests\`

---

## 1. Executive Summary & Core Philosophy

The Wine Review 3D WebGL Data Visualization Dashboard processes 129,971 wine reviews through a Python machine learning and NLP pipeline, compiles them into a custom zero-parse 4-byte aligned binary buffer (`wine_data.bin`), and visualizes the dataset as an interactive 3D "grape bunch" inverted cone using React Three Fiber, Web Workers, and `three-mesh-bvh`.

To guarantee absolute mathematical correctness, zero data corruption, sub-millisecond raycasting, and 60 FPS rendering stability, the testing infrastructure adheres to four governing principles:

1. **Progressive Testability**: Tests validate specifications and contracts independently of execution order. Each test sets up its own state and runs against formal mathematical invariants and schemas.
2. **Explicit Authoritative Expected Outputs**: Every test derives expected behavior strictly from project specifications, geometric proofs, and byte-level schema definitions rather than implementation quirks.
3. **Zero-Parse Binary Contract Verification**: Binary serialization is treated as a mission-critical hardware interface contract: exact 64-byte header, strict 4-byte TypedArray memory alignment, little-endian byte ordering, and 32-bit integer indexing preventing 65k overflow.
4. **Adversarial Boundary Resilience**: The test suite vigorously stresses edge cases, including missing data, empty reviews, high-dimensional normalization bounds, and extreme price outliers.

---

## 2. Multi-Tier Testing Methodology

The test architecture is structured into 4 primary verification tiers plus a dedicated adversarial hardening tier:

```
┌────────────────────────────────────────────────────────────────────────┐
│                   Multi-Tier Testing Architecture                      │
├────────────────────────────────────────────────────────────────────────┤
│ Tier 1: Pipeline Unit & Contract Integrity                             │
│   • CSV Ingestion, null price imputation, column validations          │
│   • UC Davis Sommelier Aroma Wheel bi-gram matching & case folding     │
│   • Dynamic k evaluation (k in [8, 20]) & TF-IDF cluster profiling     │
├────────────────────────────────────────────────────────────────────────┤
│ Tier 2: Mathematical, Algorithmic & Geometric Invariants               │
│   • Intra-cluster 3D UMAP micro coordinates: ||r|| <= 1.0              │
│   • Top-5 sensory twin cosine nearest neighbors: no self-loops, unique │
│   • Conical spiral geometry envelope & radial arching Bezier splines   │
├────────────────────────────────────────────────────────────────────────┤
│ Tier 3: Binary Buffer & Serialization Fidelity                         │
│   • Fixed 64-byte header: Magic 0x454E4957 ('WINE'), Version 1         │
│   • 4-byte alignment across all 6 sections (Float32 / Uint16 / Uint32)  │
│   • Exact file size: 64 + 44*N bytes                                   │
│   • Uint32Array neighbors preventing 16-bit integer overflow           │
│   • Byte-exact unpack and roundtrip floating point precision (<1e-6)   │
├────────────────────────────────────────────────────────────────────────┤
│ Tier 4: Frontend Type, Bundle & Runtime Integrity                      │
│   • TypeScript strict compilation (tsc -b)                             │
│   • Vite production bundle validation (npm run build)                  │
│   • Web Worker binary stream deserialization into TypedArrays          │
├────────────────────────────────────────────────────────────────────────┤
│ Tier 5: Adversarial Boundary & Stress Hardening                        │
│   • Reviews with 0 lexicon matches, special characters, null text      │
│   • N > 65,535 neighbor index stress tests                             │
│   • Corrupted magic number, misaligned byte offsets, truncated files   │
└────────────────────────────────────────────────────────────────────────┘
```

### Tier 1: Pipeline Unit & Contract Integrity
- **Objective**: Ensure data cleaning, aroma tokenization, and dynamic clustering produce compliant data structures.
- **Scope**: `test_ingest.py`, `test_lexicon.py`, `test_clustering.py`.
- **Key Assertions**: All 129,971 records preserved, zero null prices after imputation, >=80 sommelier terms in lexicon, dynamic $k \in [8, 20]$ with complete cluster coverage.

### Tier 2: Mathematical, Algorithmic & Geometric Invariants
- **Objective**: Verify that high-dimensional projections and graph algorithms satisfy spatial constraints.
- **Scope**: `test_umap.py`, `test_neighbors.py`.
- **Key Assertions**: Every point within sphere of radius 1.0 ($\|r\| \le 1.0$), exactly 5 neighbors per node, zero self-loops ($\forall i, m: n_{i,m} \neq i$), distinct neighbor indices, neighbor indices $\in [0, N-1]$.

### Tier 3: Binary Buffer & Serialization Fidelity
- **Objective**: Guarantee zero-parse binary compatibility with WebGL TypedArrays (`Float32Array`, `Uint16Array`, `Uint32Array`).
- **Scope**: `test_binary_contract.py`.
- **Key Assertions**: Header magic `0x454E4957`, version `1`, offsets divisible by 4, file size exactly $64 + 44N$, neighbors stored as `uint32` (20 bytes per record), roundtrip unpacking matches source arrays within float epsilon $10^{-6}$.

### Tier 4: Frontend Type, Bundle & Runtime Integrity
- **Objective**: Ensure the React Three Fiber application compiles without TypeScript errors and bundles cleanly.
- **Scope**: Frontend build pipeline (`tsc -b`, `vite build`).
- **Key Assertions**: Zero compile errors, zero circular dependency warnings, valid asset generation in `dist/`.

### Tier 5: Adversarial Boundary & Stress Hardening
- **Objective**: Defend against malicious inputs, schema corruption, and extreme boundary values.
- **Scope**: Incorporated across all Python test modules.
- **Key Assertions**: Malformed CSV detection, unaligned offset rejection, truncated buffer detection, non-finite float rejection, negative price prevention.

---

## 3. Feature Inventory Coverage Matrix

Mapping of all 21 project features from `PROJECT.md` to automated tests and verification mechanisms:

| Feature # | Feature Name | Target Milestone | Test File | Test Method | Test Tier |
|:---:|:---|:---:|:---|:---|:---:|
| **1** | CSV Review Ingestion & Sanitization | M1 | `test_ingest.py` | `test_csv_loading_columns`, `test_missing_price_imputation`, `test_sanitization_text_cleaning` | Tier 1 |
| **2** | UC Davis Aroma Wheel Bi-gram Filter | M1 | `test_lexicon.py` | `test_lexicon_vocabulary_completeness`, `test_bigram_extraction_accuracy`, `test_lexicon_case_insensitivity` | Tier 1 |
| **3** | Dynamic Macro Clustering ($k$) | M1 | `test_clustering.py` | `test_dynamic_k_bounds_and_metrics`, `test_cluster_assignment_completeness` | Tier 1 |
| **4** | TF-IDF Cluster Auto-Labeling | M1 | `test_clustering.py` | `test_tfidf_cluster_label_generation`, `test_cluster_centroid_statistics` | Tier 1 |
| **5** | Dense Vector Embedding | M2 | `test_clustering.py` | `test_embedding_dimensions_and_finite_values` | Tier 1 / 2 |
| **6** | Intra-Cluster 3D UMAP Reduction | M2 | `test_umap.py` | `test_umap_shape_and_finite`, `test_unit_sphere_boundary_invariant`, `test_intra_cluster_normalization` | Tier 2 |
| **7** | Sensory Twins (Top 5 Neighbors) | M2 | `test_neighbors.py` | `test_neighbor_matrix_shape_and_dtype`, `test_strictly_no_self_loops`, `test_strictly_distinct_neighbors` | Tier 2 |
| **8** | Zero-Parse `.bin` Buffer Serialization | M2 | `test_binary_contract.py` | `test_header_magic_and_version`, `test_4byte_offset_alignment`, `test_exact_file_size_formula`, `test_roundtrip_unpack_fidelity` | Tier 3 |
| **9** | JSON Metadata Serialization | M2 | `test_binary_contract.py` | `test_metadata_json_schema_and_keys` | Tier 3 |
| **10** | R3F Scene & InstancedMesh | M3 | Frontend Build | `tsc -b && vite build` (Components: `InstancedWines.tsx`, `WineScene.tsx`) | Tier 4 |
| **11** | Web Worker Binary Loader | M3 | `test_binary_contract.py` / Frontend | `test_binary_typed_array_views`, `binaryLoader.worker.ts` | Tier 3 / 4 |
| **12** | Conical Grape Bunch Geometry | M3 | `test_umap.py` / Math | `test_conical_spiral_envelope_math` | Tier 2 / 4 |
| **13** | Grape Boundary Spheres (Fresnel) | M3 | Frontend Build | Shader & mesh compilation (`ClusterSpheres.tsx`) | Tier 4 |
| **14** | Emissive Bloom on 92+ Wines | M3 | `test_binary_contract.py` / Frontend | `test_high_score_wine_threshold_filtering`, Postprocessing bundle | Tier 3 / 4 |
| **15** | Fast BVH Hover Detection | M4 | Frontend Build | `three-mesh-bvh` integration typecheck | Tier 4 |
| **16** | Dynamic 3D Bezier Splines | M4 | `test_neighbors.py` / Math | `test_bezier_spline_radial_outward_control_points` | Tier 2 / 4 |
| **17** | shadcn/ui Dashboard Controls | M4 | Frontend Build | UI components typecheck (`ControlHUD.tsx`, `FilterSliders.tsx`) | Tier 4 |
| **18** | Vertex Shader GPU Filtering | M4 | `test_binary_contract.py` / Frontend | Score & price attribute packing, Shader uniforms | Tier 3 / 4 |
| **19** | Sensory Twin & Budget Dupe Drawer | M4 | `test_neighbors.py` / Frontend | `test_cheaper_sensory_twin_lookup` | Tier 2 / 4 |
| **20** | Automated Pipeline Contract Tests | E2E & M5 | `tests/` Suite | Full `pytest tests/` run (All 6 test modules) | Tier 1-3 |
| **21** | TypeScript & Vite E2E Verification | E2E & M5 | Frontend Tooling | `tsc -b && vite build` | Tier 4 |

---

## 4. Test Suite Structure & Layout

The automated test suite is co-located under `c:\wine_review_dataviz\tests\`:

```
c:\wine_review_dataviz\tests\
├── conftest.py              # Shared fixtures, sample synthetic datasets, contract validators
├── test_ingest.py           # Ingestion, schema validation, missing price imputation
├── test_lexicon.py          # Aroma vocabulary completeness, bi-gram extraction accuracy
├── test_clustering.py       # Dynamic k evaluation, metric selection, TF-IDF cluster labeling
├── test_umap.py             # Intra-cluster 3D coordinates, unit sphere bounding, conical math
├── test_neighbors.py        # Top-5 sensory twins, non-self-loop invariant, distinct neighbor set
└── test_binary_contract.py  # 64-byte header, 4-byte offset alignment, Uint32Array neighbors, unpack
```

---

## 5. Execution Guide & Runner Commands

### Python Pipeline Test Runner
Run the entire automated test suite:
```bash
# Run all tests with standard summary
python -m pytest tests/

# Run with verbose output showing individual test cases
python -m pytest -v tests/

# Run specific test modules
python -m pytest -v tests/test_binary_contract.py
python -m pytest -v tests/test_neighbors.py
python -m pytest -v tests/test_umap.py
python -m pytest -v tests/test_clustering.py
python -m pytest -v tests/test_lexicon.py
python -m pytest -v tests/test_ingest.py
```

### Frontend Build & Typecheck Runner
Validate frontend static typing and production bundling:
```bash
cd frontend
npm run build
```

---

## 6. Mathematical Invariants & Reference Oracles

### A. Unit Sphere Bounding Invariant
For any micro coordinate $\vec{U}_i = (x_i, y_i, z_i)$ generated by intra-cluster UMAP:
$$\| \vec{U}_i \|_2 = \sqrt{x_i^2 + y_i^2 + z_i^2} \le 1.0 + \epsilon \quad (\epsilon = 10^{-5})$$
Any coordinate exceeding $1.0$ violates the cluster bounding sphere envelope and breaks the visual separation of grape clusters.

### B. Sensory Twin Non-Self-Loop & Uniqueness Invariant
For each wine $i \in [0, N-1]$ and its top-5 neighbor indices $(n_{i,0}, n_{i,1}, n_{i,2}, n_{i,3}, n_{i,4})$:
$$n_{i,m} \neq i \quad \forall m \in \{0, 1, 2, 3, 4\}$$
$$|\{n_{i,0}, n_{i,1}, n_{i,2}, n_{i,3}, n_{i,4}\}| = 5$$
$$0 \le n_{i,m} < N \quad \forall m \in \{0, 1, 2, 3, 4\}$$

### C. Zero-Parse Binary Layout & Alignment Invariant
- **Header Length**: Exactly 64 bytes.
- **Section Offsets**:
  - `offset_positions` = $64$ (multiple of 4 for `Float32Array`)
  - `offset_scores` = $64 + 12N$ (multiple of 4 for `Float32Array`)
  - `offset_prices` = $64 + 16N$ (multiple of 4 for `Float32Array`)
  - `offset_clusters` = $64 + 20N$ (multiple of 4, multiple of 2 for `Uint16Array`)
  - `offset_regions` = $64 + 22N$ (multiple of 2 for `Uint16Array`)
  - `offset_neighbors` = $64 + 24N$ (multiple of 4 for `Uint32Array`; $24N$ guarantees 4-byte alignment for any $N$)
- **Total Payload Size**: Exactly $64 + 44N$ bytes.
- **Neighbor Dtype**: Strictly 32-bit unsigned integers (`uint32` / `Uint32Array`). Because $N = 129,971 > 65,535$, 16-bit indices would wrap around and corrupt neighbor links.

---

## 7. Pass/Fail Thresholds & Quality Gates

| Metric | Target / Gate | Enforcement |
|---|---|---|
| **Pipeline Test Suite** | 100% Pass (0 failures, 0 errors) | `pytest tests/` exit code 0 |
| **File Size Exactness** | Exactly $64 + 44N$ bytes | Checked in `test_binary_contract.py` |
| **TypedArray Alignment** | Float32/Uint32 $\% 4 == 0$; Uint16 $\% 2 == 0$ | Checked in `test_binary_contract.py` |
| **Self-Loop Tolerance** | Exactly 0 self-loops | Checked in `test_neighbors.py` |
| **Sphere Radius Tolerance** | Max radius $\le 1.00001$ | Checked in `test_umap.py` |
| **Frontend Compilation** | 0 TypeScript errors | `tsc -b` exit code 0 |
| **Frontend Production Build** | Clean Vite bundle in `dist/` | `vite build` exit code 0 |
