# Implementation Plan: Wine Review DataViz

> [!NOTE]
> **Upgraded Architecture Plan Available:**  
> For the comprehensive, upgraded sensory pipeline plan addressing the 47% mega-cluster, grounded LLM distillation, reviewer bias elimination, and zero-hallucination verification, see [`FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md`](file:///c:/wine_review_dataviz/docs/FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md).

This document outlines the concrete technical implementation plan based on our initial design alignment.

## 1. Data Pipeline & Aroma Engineering (Python)
**Stack:** `pandas`, `spacy`, `sentence-transformers`, `scikit-learn`, `umap-learn`, `numpy`

- **Lexicon Integration:** Hardcode a predefined industry-standard lexicon (based on UC Davis Wine Aroma Wheel) directly into the Python script to act as a filter for n-gram extraction.
- **NLP & Embedding:** Clean `winemag-data-130k-v2.csv`. Extract flavor descriptors using `spaCy` matching the lexicon. Pass strings through `all-MiniLM-L6-v2` to generate 384-dimensional embeddings.

## 2. Clustering, Topography & Export
- **Dynamic Macro Clustering:** Instead of a hardcoded $k=14$, evaluate the optimal number of macro clusters dynamically using ML metrics (e.g., Silhouette Score / HDBSCAN / K-Means with Elbow method).
- **Intra-cluster UMAP:** Reduce 384D vectors to 3D internal coordinates ($x, y, z$) per cluster, normalized to a unit sphere.
- **Precompute Bridges:** Use `NearestNeighbors` (Cosine) to find the top 5 matches per wine. Store these as integer indices.
- **Binary Export:** Pack the final dataframe into a custom binary `.bin` file. 
  - Layout: `[X, Y, Z, Score, Price, ClusterID, RegionID, Neighbor1...Neighbor5]`.
  - Type: Flat chunked `Float32Array` and `Uint16Array`/`Uint32Array`. 
  - *Benefit:* Zero parsing overhead on the Web Worker; loads directly into WebGL memory.

## 3. WebGL Engine & 3D Cluster Formation (React Three Fiber)
**Stack:** `three`, `@react-three/fiber`, `@react-three/drei`, `@react-three/postprocessing`

- **Procedural Layout:** Given the dynamic $k$ clusters, use a lightweight physics packing algorithm (or procedural logic) to arrange the $k$ cluster centers into a tapered "grape bunch" silhouette (wider top, tapered bottom).
- **GPU Instancing:** A single `THREE.InstancedMesh` renders all 130k nodes.
- **Shaders:**
  - Standard material with custom vertex shader logic mapping node coordinates: `Position = ClusterCenter + IntraUmapCoords`.
  - `UnrealBloomPass` with emissive thresholds so only 92+ rated wines glow.
- **Macro Boundaries:** Render a semi-transparent sphere with a Fresnel shader at each cluster center to create the "skin" of the macro grape.

## 4. UI Shell & Interaction (Frontend)
**Stack:** `React`, `Tailwind CSS`, `shadcn/ui`, `three-mesh-bvh`

- **UI Layer:** Use `shadcn/ui` components (Slider, Select, Drawer, Card) floating over the WebGL canvas.
- **Fast Raycasting:** Implement `three-mesh-bvh` to build a spatial index for the 130k `InstancedMesh`. This ensures 60FPS when hovering over nodes.
- **Hover Connections:** On node hover, read the 5 precomputed neighbor indices from the binary buffer and render `THREE.QuadraticBezierCurve3` splines connecting them.
- **Dynamic Filtering:** Link UI Sliders (Score, Price) to GPU Uniforms in the InstancedMesh vertex shader. Nodes outside the range shrink to `scale=0` instantly without JS overhead.

## 5. Next Steps for Execution
1. Implement Phase 1 & 2 Python scripts (Ingestion -> NLP -> ML -> Binary Export).
2. Set up the Vite/R3F basic scene and Binary loader Web Worker.
3. Integrate `three-mesh-bvh` and `InstancedMesh`.
4. Layer in the `shadcn/ui` dashboard controls.
