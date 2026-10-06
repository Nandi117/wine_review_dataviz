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
