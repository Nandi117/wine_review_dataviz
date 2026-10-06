# Wine Review DataViz: Architecture & Concept

## Overview
An interactive 3D WebGL data visualization dashboard for 130,000 wine reviews. Wines are mapped into high-dimensional sensory representations using NLP, clustered into 14 macro "grapes", and visualized in a 3D browser environment using React Three Fiber.

## 5-Phase Implementation Plan

### Phase 1: Data Ingestion & Aroma Feature Engineering
- **Input:** Kaggle dataset `winemag-data-130k-v2.csv`.
- **Cleaning:** Filter nulls, standardize varietals (Red, White, Rosé, Sparkling), deduplicate.
- **NLP (spaCy):** Extract sensory bi-grams and descriptors using a sommelier lexicon.
- **Embeddings (sentence-transformers):** Generate 384-dimensional dense semantic embeddings (`all-MiniLM-L6-v2`).

### Phase 2: Clustering, Topography & Bridge Precomputation
- **Macro Clustering:** k-Means / GMM to form 14 clusters, auto-labeled via TF-IDF.
- **Micro Coordinates:** UMAP to compute internal 3D coordinates ($x, y, z$), normalized to a unit sphere $r \le 1.0$.
- **Sensory Twins:** Compute top 5 Nearest Neighbors (Cosine Distance) and store as indices.
- **Payload:** Export compressed binary format (Apache Arrow or custom Float32Array/Uint16Array) for fast web loading (~15-20 MB).

### Phase 3: WebGL Engine & 3D Cluster Formation
- **Engine:** Three.js / React Three Fiber.
- **Layout:** 14 target center coordinates forming an inverted cone (grape bunch).
- **Instancing:** Single `THREE.InstancedMesh` for all 130k nodes to ensure 60fps performance.
- **Shaders:** 
  - Fresnel/Glass shader for macro grape boundary spheres.
  - UnrealBloomPass (via `@react-three/postprocessing`) to glow high-scoring wines (92+).

### Phase 4: UI Shell, Terroir Fingerprinting & Interaction
- **UI Overlay:** 
  - Region selector (dims non-matching nodes to 5% opacity).
  - Score/Price dual sliders (mapped to GPU vertex shader uniforms for instant filtering).
- **Interaction:** GPU raycasting on hover, revealing 3D Bezier splines connecting to top 5 sensory twins.
- **Drawer:** Clicking a node locks the camera and displays detailed review data and "budget dupes".

### Phase 5: Optimization & Deployment
- **Streaming:** Load binary data via Web Workers.
- **Performance:** Implement LOD (Level of Detail) and View Frustum Culling.
