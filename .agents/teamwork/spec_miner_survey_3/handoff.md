# Handoff Report — Survey Spec Miner 3 (Specification & Interface Contracts)

## 1. Observation
1. **Authoritative User Request**:
   - `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md` (lines 11, 18-36) specifies:
     - 130,000 wine reviews interactive 3D WebGL visualization dashboard.
     - Python ML pipeline: NLP aroma bi-gram filter using hardcoded industry lexicon, dynamic macro clustering ($k$), UMAP dimensionality reduction, and custom binary `.bin` export containing coordinates, scores, prices, cluster IDs, and precomputed top 5 neighbor indices.
     - WebGL frontend: React Three Fiber, Web Worker `.bin` loader, single `InstancedMesh` for 130k nodes in an inverted cone shape, `three-mesh-bvh` CPU hover raycasting, 3D Bezier splines to neighbors, `shadcn/ui` slider and region selector overlay.
     - Automated verification: `pytest` passing on format and shapes, `npm run build` succeeding without TypeScript or Vite errors.
     - Visual verification: independent agent verifies 3D canvas mounts without console errors and UI overlay is visible and accessible.
2. **Existing Workspace State**:
   - `data/raw/winemag-data-130k-v2.csv` directly verified: 129,971 rows, 14 columns (`points` range 80–100, `price` range $4–$1900 with 8,996 nulls, 10,016 duplicate descriptions).
   - `frontend/package.json` contains React 19.2.8, Vite 8.3.0, TypeScript 6.0.2.
   - `web-app/package.json` contains `@react-three/fiber` (^9.8.1), `@react-three/drei` (^10.7.9), `@react-three/postprocessing` (^3.1.3), `three` (^0.186.1), `apache-arrow` (^21.2.0).
   - System Python 3.13.2 has `pytest` 9.1.1, `pandas` 2.3.3, `numpy` 2.2.6, `scikit-learn` 1.8.0, `scipy` 1.17.1, `pyarrow` 23.0.1, `torch` 2.13.0 installed.
   - Node v22.16.0 and npm 10.9.2 are available.
3. **Design Documents**:
   - `docs/CONCEPT.md` and `docs/IMPLEMENTATION_PLAN.md` describe 14 macro grape clusters, inverted cone layout, TF-IDF auto-labeling, Fresnel boundary sphere shaders, UnrealBloomPass for 92+ point wines, and `three-mesh-bvh` raycasting.

## 2. Logic Chain
1. *From Observation 1 & 2 regarding dataset size ($N = 129,971$)*:
   - Because $N > 65,535$, indices for the global nearest neighbor graph cannot fit in a 16-bit unsigned integer (`Uint16Array` max value is 65,535). Using `Uint16Array` would wrap around modulo 65,536, causing neighbors to connect to completely incorrect wines. Therefore, neighbor indices must be specified as `Uint32Array` (4 bytes each).
2. *From Observation 1 regarding zero-parse WebGL loading*:
   - To instantiate JavaScript typed array views (`new Float32Array(buffer, offset, length)`, `new Uint32Array(...)`) with zero allocations and zero copy, every section offset in the binary buffer must be 4-byte aligned (multiples of 4).
   - Specifying a 64-byte header followed by contiguous columnar arrays ($12N$ bytes for positions, $4N$ for scores, $4N$ for prices, $2N$ for cluster IDs, $2N$ for region IDs, and $20N$ for neighbors) guarantees exact 4-byte alignment throughout, because $12N + 4N + 4N + 2N + 2N = 24N$, which is divisible by 4.
   - Total uncompressed binary payload for $N = 130,000$ is exactly $64 + 44N = 5,720,064$ bytes (~5.45 MB), compressing to ~2.4 MB over HTTP, loading in $< 150\text{ ms}$ and parsing in $< 1\text{ ms}$.
3. *From Observation 1 & 3 regarding dynamic macro clustering and inverted cone geometry*:
   - Hardcoding 14 tiers breaks if dynamic evaluation chooses $k=11$ or $k=16$.
   - A Generalized Fibonacci Conical Spiral:
     $Y_c = -H/2 + t_c \cdot H$, $R(t_c) = R_{\text{bottom}} + t_c^{\gamma} \cdot (R_{\text{top}} - R_{\text{bottom}})$, and $\theta_c = c \cdot 137.5077^\circ$
     mathematically generates a non-overlapping, natural grape bunch arrangement for ANY dynamic $k \in [8, 30]$.
4. *From Observation 1 regarding 3D Bezier splines*:
   - Connecting nodes directly across the cone would cause straight lines to intersect through inner cluster centers.
   - Calculating an arched control point $\vec{CP} = \vec{M} + h_{\text{arch}} \cdot \hat{r}_{\text{outward}}$ ensures that splines gracefully loop outward around the perimeter of the grape bunch.
5. *From Observation 1 & 2 regarding testing*:
   - Decoupled testing requires `pytest` to assert both mathematical shape validity (no NaNs, no self-loops, distinct top 5 neighbors) and byte-level schema compliance (magic number `0x454E4957`, exact size $64 + 44N$, 4-byte alignment).
   - Frontend verification requires `npm run build` and headless browser canvas mounting to verify 60 FPS instancing and interactive UI sliders without console errors.

## 3. Caveats
- The raw dataset has 8,996 rows with missing prices and 10,016 duplicate descriptions. The pipeline implementation can either impute missing prices (e.g. median by variety) or filter them out. The binary buffer header stores dynamic record count $N$, ensuring the frontend adapts seamlessly regardless of whether $N = 129,971$ or filtered $N \approx 111,000$.
- Generating 384D transformer embeddings on CPU for 130,000 items can take 15–30 minutes without GPU acceleration; a fast developer mode (sampling or TF-IDF + TruncatedSVD) should be provided for rapid integration test iterations.

## 4. Conclusion
All requirements, constraints, binary interface contracts, geometry formulas, and verification specifications have been completely extracted, reconciled, and documented in `c:\wine_review_dataviz\.agents\teamwork\spec_miner_survey_3\spec_report.md`.
Key outputs delivered:
1. Feature inventory (21 distinct features across R1, R2, R3, and Acceptance Criteria) with error behavior and discovery source.
2. 12 edge cases and observed/required handling.
3. Byte-exact `.bin` buffer schema with 64-byte header, 4-byte aligned columnar layouts, and `Uint32Array` neighbor indices.
4. Closed-form Fibonacci Conical Spiral formulas and outward-arched Quadratic Bezier spline equations.
5. Pytest suite specification (13 test cases) and frontend build/visual verification plan.

## 5. Verification Method
1. Inspect the full specification report:
   `view_file(AbsolutePath="c:\\wine_review_dataviz\\.agents\\teamwork\\spec_miner_survey_3\\spec_report.md")`
2. Validate binary buffer schema math:
   Run Python verification to verify header and alignment:
   `python -c "N=129971; total = 64 + 44*N; print('Total bytes:', total); print('Align 4:', (64 + 24*N)%4 == 0)"`
3. Inspect `DISPATCH.md`, `BRIEFING.md`, and `progress.md` in this directory to confirm all protocol steps were fulfilled.
