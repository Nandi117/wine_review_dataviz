# Project: Wine Review 3D WebGL Data Visualization Dashboard

## Architecture
- **Data Pipeline**: Python 3.13 (`data_pipeline/`), ingesting `data/raw/winemag-data-130k-v2.csv` (129,971 records).
  - NLP Aroma Lexicon matching using UC Davis Sommelier Aroma Wheel bi-grams.
  - Semantic dense vector embeddings (384D / fast SVD).
  - Dynamic macro clustering evaluation ($k \in [8, 20]$) using Silhouette / Calinski-Harabasz / Davies-Bouldin metrics; TF-IDF cluster labeling.
  - 3D intra-cluster UMAP micro coordinates normalized within unit sphere $\|r\| \le 1.0$.
  - Precomputed top-5 nearest neighbor sensory twin graph via Cosine similarity.
  - Zero-parse 4-byte aligned binary buffer serialization (`public/wine_data.bin`, 5.45 MB) and companion metadata (`public/wine_meta.json`).
- **Frontend**: Vite + React 19 + TypeScript (`frontend/`), React Three Fiber (R3F), Drei, `three-mesh-bvh`, Tailwind CSS, `shadcn/ui`.
  - Web Worker binary streaming loader with zero-copy Transferable ArrayBuffer.
  - Single `THREE.InstancedMesh` rendering 130,000 instances at 60 FPS in 1 draw call.
  - Inverted cone ("grape bunch") geometry layout via Generalized Fibonacci Conical Spiral.
  - Cluster boundary Fresnel spheres and selective emissive bloom on 92+ point wines.
  - Sub-millisecond CPU raycasting via two-phase cluster bounding sphere + `three-mesh-bvh`.
  - Outward-arched 3D Quadratic Bezier splines connecting hovered nodes to 5 neighbor twins.
  - GPU vertex shader uniform filtering for 0ms CPU latency on price/score sliders.
  - Floating `shadcn/ui` control HUD with sliders, region/variety selectors, and wine details drawer.
- **Testing & Verification**:
  - Python automated contract/shape test suite (`pytest tests/`).
  - Frontend typecheck and build validation (`tsc -b && vite build`).
  - Headless/visual verification (canvas mount without errors, interactive controls).

## Code Layout
```
c:\wine_review_dataviz\
├── data\
│   └── raw\
│       └── winemag-data-130k-v2.csv
├── data_pipeline\
│   ├── __init__.py
│   ├── config.py
│   ├── ingest.py
│   ├── lexicon.py
│   ├── clustering.py
│   ├── embedding.py
│   ├── umap_model.py
│   ├── neighbors.py
│   ├── export_bin.py
│   └── main.py
├── tests\
│   ├── test_ingest.py
│   ├── test_lexicon.py
│   ├── test_clustering.py
│   ├── test_umap.py
│   ├── test_neighbors.py
│   └── test_binary_contract.py
├── frontend\
│   ├── public\
│   │   ├── wine_data.bin
│   │   └── wine_meta.json
│   ├── src\
│   │   ├── components\
│   │   │   ├── canvas\
│   │   │   │   ├── WineScene.tsx
│   │   │   │   ├── InstancedWines.tsx
│   │   │   │   ├── ClusterSpheres.tsx
│   │   │   │   └── NeighborSplines.tsx
│   │   │   ├── overlay\
│   │   │   │   ├── ControlHUD.tsx
│   │   │   │   ├── FilterSliders.tsx
│   │   │   │   ├── RegionSelector.tsx
│   │   │   │   └── WineDetailsDrawer.tsx
│   │   │   └── ui\
│   │   ├── workers\
│   │   │   └── binaryLoader.worker.ts
│   │   ├── math\
│   │   │   ├── conicalLayout.ts
│   │   │   └── bezierSpline.ts
│   │   ├── types\
│   │   │   └── wine.ts
│   │   ├── App.tsx
│   │   └── main.tsx
│   └── package.json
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

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | Python Data Pipeline Core | Features 1-4: Ingestion, aroma lexicon bi-grams, dynamic $k$ clustering, TF-IDF auto-labeling | None | PLANNED |
| M2 | Embedding, UMAP, Neighbors & Binary Export | Features 5-9: Dense embeddings, 3D UMAP unit spheres, top-5 neighbors, 4-byte aligned `.bin` + metadata JSON | M1 | PLANNED |
| M3 | WebGL R3F Core Engine & Conical InstancedMesh | Features 10-14: Worker `.bin` loader, single InstancedMesh (130k nodes), conical layout, Fresnel spheres, bloom | M2 | PLANNED |
| M4 | Raycasting, 3D Bezier Splines & UI Overlay | Features 15-19: `three-mesh-bvh` raycast, outward Bezier splines, GPU shader filtering, shadcn/ui controls & drawer | M3 | PLANNED |
| M5 | E2E Integration, Verification & Hardening | Features 20-21: 100% pass of E2E test suite (Tiers 1-4) + adversarial coverage hardening (Tier 5) | M1-M4, TEST_READY | PLANNED |

## Interface Contracts

### Python Pipeline Export ↔ Frontend Binary Loader
- Binary file: `public/wine_data.bin` (or `data/wine_data.bin` copied to `frontend/public/wine_data.bin`).
- Header: Fixed 64 bytes, little-endian:
  - `0x00` (uint32): Magic `0x454E4957` (`WINE`)
  - `0x04` (uint32): Version `1`
  - `0x08` (uint32): Record count $N$ (e.g. 129,971)
  - `0x0C` (uint32): Cluster count $k$ (dynamic, e.g. 14)
  - `0x10` (uint32): Neighbors count `5`
  - `0x14` (uint32): Flags `0`
  - `0x18` (uint32): Offset positions (`64`)
  - `0x1C` (uint32): Offset scores (`64 + 12*N`)
  - `0x20` (uint32): Offset prices (`64 + 16*N`)
  - `0x24` (uint32): Offset cluster IDs (`64 + 20*N`)
  - `0x28` (uint32): Offset region IDs (`64 + 22*N`)
  - `0x2C` (uint32): Offset neighbor indices (`64 + 24*N`)
  - `0x30..0x3F`: Reserved 16 bytes (zeroes)
- All section byte offsets are strictly divisible by 4 (4-byte aligned).
- Neighbors array MUST be `Uint32Array` (20 bytes per record) because $N = 129,971 > 65,535$.
- Total file size: exactly $64 + 44N$ bytes.

### Conical Geometry Contract
- Parameters: $H = 200.0, R_{\text{top}} = 85.0, R_{\text{bottom}} = 12.0$.
- Spiral: $t_c = (c + 0.5) / k, Y_c = -H/2 + t_c \cdot H, R_c = R_{\text{bottom}} + t_c^{0.85} \cdot (R_{\text{top}} - R_{\text{bottom}}), \theta_c = c \cdot 137.5077^\circ$.
- Macro cluster center: $\vec{C}_c = (R_c \cos\theta_c, Y_c, R_c \sin\theta_c)$.
- Wine node world position: $\vec{P}_i = \vec{C}_{\text{cluster}(i)} + 24.0 \cdot \vec{U}_i$.

### Bezier Spline Contract
- For hovered node $\vec{P}_i$ and neighbor $\vec{P}_m$:
  - Midpoint $\vec{M} = (\vec{P}_i + \vec{P}_m) / 2$.
  - Outward radial unit vector in XZ plane: $\hat{r} = (M_x, 0, M_z) / \sqrt{M_x^2 + M_z^2 + \epsilon}$.
  - Control point: $\vec{CP} = \vec{M} + 18.0 \cdot \hat{r}$.
  - Spline curve: `QuadraticBezierCurve3(P_i, CP, P_m)`.
