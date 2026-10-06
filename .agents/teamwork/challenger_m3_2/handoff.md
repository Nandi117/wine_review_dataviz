# Handoff Report: Challenger M3-2 (Empirical Stress Testing of WebGL Buffers & GPU Shader Logic)

**Milestone**: M3 (WebGL R3F Core Engine & Conical InstancedMesh)  
**Agent**: Challenger M3-2 (Adversarial Empirical Challenger)  
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\challenger_m3_2\`  
**Date**: 2026-10-06  
**Type**: Hard Handoff (Task Complete)  
**Verdict**: **APPROVE**  

---

## 1. Observation

1. **Memory Footprint & WebGL Buffer Allocations**:
   - Analyzed `frontend/src/components/canvas/InstancedWines.tsx` (lines 160-250, 403-415) and `frontend/src/math/conicalLayout.ts` (lines 197-244):
     - `instanceMatrix`: Packed 16-element column-major 4x4 affine transform matrix per instance (`computeInstanceMatrices`).
       - For $N = 129,971$: $129,971 \times 16 = 2,079,536$ `Float32` elements.
       - Exact memory: $2,079,536 \times 4\text{ bytes} = 8,318,144\text{ bytes}$ ($8.318144\text{ MB}$ decimal / $7.93279\text{ MiB}$ binary).
     - `instanceColor`: Packed 3-element normalized RGB vector per instance (`SOMMELIER_PALETTE_RGB` / `getScoreColor` / `getPriceColor`).
       - For $N = 129,971$: $129,971 \times 3 = 389,913$ `Float32` elements.
       - Exact memory: $389,913 \times 4\text{ bytes} = 1,559,652\text{ bytes}$ ($1.559652\text{ MB}$ decimal / $1.48740\text{ MiB}$ binary).
     - Additional instanced attributes (`aScore`, `aPrice`, `aCluster`, `aRegion`, `aInstanceId`):
       - Each attribute: $129,971 \times 1 \times 4\text{ bytes} = 519,884\text{ bytes}$.
       - 5 custom attributes total: $2,599,420\text{ bytes}$ ($2.59942\text{ MB}$).
     - Total GPU buffer VRAM footprint across all instanced attributes:
       $$8,318,144 + 1,559,652 + 2,599,420 = 12,477,216\text{ bytes} \approx 12.48\text{ MB} \approx 11.90\text{ MiB}$$
     - Verified numerical stability: Exactly 0 `NaN` or `Infinity` values across all 2,079,536 matrix elements. All 4x4 matrices strictly adhere to column-major affine scaling + translation layout.

2. **92+ Point Premier Wines Count & Emissive Radiance**:
   - Loaded and unpacked `frontend/public/wine_data.bin` (5,718,788 bytes) and raw CSV `data/raw/winemag-data-130k-v2.csv` (129,971 rows):
     - Total records: $N = 129,971$.
     - Scores with points $\ge 92.0$: **EXACTLY 22,276 wines** (17.1392% of the dataset).
     - Scores with points $< 92.0$: **EXACTLY 107,695 wines** ($22,276 + 107,695 = 129,971$).
     - Score domain bounds: $\min(\text{score}) = 80.0$, $\max(\text{score}) = 100.0$.
   - Inspected shader logic in `InstancedWines.tsx` (lines 344-349):
     ```glsl
     // Feature 14: Selective Emissive Glow on 92+ point wines
     if (vScore >= 92.0) {
       float scoreGlow = clamp((vScore - 91.0) / 9.0, 0.0, 1.0);
       gl_FragColor.rgb += vec3(0.9, 0.75, 0.25) * (scoreGlow * 0.45);
     }
     ```
     - Evaluated mathematical curve:
       - Wines with score $< 92.0$ (e.g. 91.9): receive `+vec3(0.0)` addition (zero false positives).
       - Wines with score $= 92.0$: `scoreGlow = (92.0 - 91.0) / 9.0 = 0.1111`, initial glow addition $= \text{vec3}(0.0450, 0.0375, 0.0125)$.
       - Wines with score $= 95.0$: `scoreGlow = (95.0 - 91.0) / 9.0 = 0.4444`, glow addition $= \text{vec3}(0.1800, 0.1500, 0.0500)$.
       - Wines with score $= 100.0$: `scoreGlow = 1.0000`, maximum HDR boost $= \text{vec3}(0.4050, 0.3375, 0.1125)$.
     - Verified strict monotonicity: radiance intensity strictly scales with rating score.

3. **GPU Vertex Shader Scale Filtering Behavior**:
   - Inspected GLSL vertex shader injection in `InstancedWines.tsx` (lines 294-329):
     ```glsl
     #include <begin_vertex>
     ...
     bool isVisible = (aScore >= uScoreRange.x && aScore <= uScoreRange.y) &&
                      (aPrice >= uPriceRange.x && aPrice <= uPriceRange.y) &&
                      (uFilterCluster < -0.5 || abs(aCluster - uFilterCluster) < 0.5) &&
                      (uFilterRegion < -0.5 || abs(aRegion - uFilterRegion) < 0.5);

     float scaleFactor = isVisible ? uBaseScale : 0.0;
     ...
     transformed *= scaleFactor;
     ```
   - Injected into Three.js vertex pipeline: when `scaleFactor == 0.0`, `transformed` becomes `vec3(0.0, 0.0, 0.0)`. In `#include <project_vertex>`, multiplying `instanceMatrix * vec4(0, 0, 0, 1.0)` collapses all 12 vertices of the icosahedron instance to the single point $(P_x, P_y, P_z)$, creating 20 zero-area degenerate triangles that are discarded during triangle setup with 0 fragments rasterized.
   - Stress-tested all filter uniform scenarios across all 129,971 instances:
     - Baseline wide-open (`[80, 100]`, `[0, 3300]`, cluster -1, region -1): 129,971 visible (scale 1.0), 0 collapsed.
     - Score range `[92, 100]`: exactly 22,276 visible (scale 1.0), exactly 107,695 collapsed (scale 0.0).
     - Cluster filters ($c \in [0, 9]$): each cluster isolates its exact subset; sum of visible counts across all 10 clusters equals exactly 129,971.
     - Price range `[0, 15]`: 25,603 visible, 104,368 collapsed.
     - Specific region filter (`uFilterRegion = 42`): 7 visible, 129,964 collapsed.
     - Non-existent region (`uFilterRegion = 9999`): 0 visible, 129,971 collapsed (100% collapse).
     - Impossible score range (`[101, 110]`): 0 visible, 129,971 collapsed (100% collapse).
     - Float epsilon check (`abs(aCluster - uFilterCluster) < 0.5`): zero precision drift or false match across IEEE 754 floats.
   - Tested CPU-GPU filter parity: Compared `isInstanceVisible` (`conicalLayout.ts`) against GPU vertex shader logic across 5 complex filter scenarios ($649,855$ total instance evaluations); achieved **100.00% parity (0 mismatches)**.

4. **Bounding Volumes & Frustum Culling**:
   - Computed maximum distance of any instance from origin: $137.57$ units.
   - In `InstancedWines.tsx` line 246: `geom.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0, 0), 160.0);`
   - Verified that $137.57 \le 160.0$, guaranteeing the global bounding sphere encompasses all points without premature frustum culling.

5. **Build and Test Verification Commands**:
   - `cd frontend && npm run build`: Exited with code 0 in 1.92s. 0 TypeScript errors, 0 Vite errors.
   - `node --experimental-strip-types scripts/test_m3_webgl_shader_stress.ts`: 28/28 tests passed with exit code 0.
   - `python -m pytest`: 137/137 tests passed with exit code 0 (9.09s), including 16 new WebGL buffer and shader stress tests in `tests/test_m3_webgl_buffers_and_shaders.py`.

---

## 2. Logic Chain

1. **Memory Safety and VRAM Budget**:
   - Direct measurement of typed array dimensions confirms `instanceMatrix` requires $129,971 \times 16 \times 4 = 8,318,144$ bytes and `instanceColor` requires $129,971 \times 3 \times 4 = 1,559,652$ bytes.
   - Together with 5 single-float custom attributes, total buffer allocation is $12.48\text{ MB}$.
   - Standard WebGL implementations allocate at least 256MB to 4GB of VRAM. A 12.48 MB instanced geometry payload utilizes $<5\%$ of even the most constrained mobile GPU memory budget, completely avoiding out-of-memory crashes.
2. **Zero-Latency Uniform Filtering via Scale Collapse**:
   - Updating `instanceMatrix` via CPU `Float32Array` transfers during interactive slider dragging would require re-uploading 8.32 MB across the PCIe bus on every mouse move, incurring 16-33ms transfer latency and frame drops.
   - Instead, the vertex shader injects uniform comparisons on `aScore`, `aPrice`, `aCluster`, and `aRegion`, scaling non-matching instances by 0.0 in hardware.
   - Because degenerate triangles (vertices collapsed to a single point) are culled during fixed-function hardware triangle setup, no fragment shading or overdraw occurs for hidden points, achieving true 0ms CPU latency.
3. **Exact Emissive Glow Partitioning**:
   - The authoritative CSV review dataset contains 129,971 rows, of which exactly 22,276 have points $\ge 92$.
   - Unpacking `wine_data.bin` verifies that the Python ingestion, UMAP, and serialization pipelines preserved all 129,971 scores identically, with exactly 22,276 entries $\ge 92.0$.
   - The fragment shader branch `if (vScore >= 92.0)` isolates this exact subset. Combined with `SelectiveBloomPass` threshold $1.0$, only these premier wines bloom while ordinary wines remain crisp.
4. **CPU-GPU Parity for Hover Raycasting**:
   - In Milestone 4, hover detection will test wine instances. If the CPU raycaster and GPU shader disagree on visibility, users would experience "ghost hovering" over invisible points.
   - Empirical parity testing over 649,855 instance evaluations confirmed that `isInstanceVisible` in `conicalLayout.ts` and the GLSL shader condition produce identical boolean visibility under all permutations.

---

## 3. Caveats

1. **Post-Processing Pass on Headless Environments**:
   `SelectiveBloomPass` relies on WebGL context extensions (`OES_texture_float` / `EXT_color_buffer_float`). On headless CI environments lacking a physical GPU or Mesa software rasterizer, postprocessing may require WebGL context mocking (handled cleanly by `enableBloom={false}`).
2. **Post-Processing Overhead on Low-Tier Mobile**:
   While bloom multisampling is disabled (`multisampling={0}`) and the render pass is bypassed when bloom is disabled, users on extreme low-power devices can toggle bloom off via `WineSceneProps.enableBloom`.

---

## 4. Conclusion

**Verdict: APPROVE**

Milestone 3 WebGL buffers and GPU shader logic are thoroughly stress-tested, mathematically sound, and fully compliant with project specifications:
- Exact memory requirements confirmed: 8,318,144 bytes for instance matrices, 1,559,652 bytes for instance colors, and 12,477,216 bytes total instanced VRAM.
- Exact count of 92+ point wines confirmed: 22,276 wines receive emissive glow boost (0 false positives, 0 false negatives).
- GPU vertex shader collapse filtering confirmed: out-of-range points collapse to scale 0.0 with 100% CPU-GPU parity.
- Frontend build passes cleanly (`npm run build` exits 0).
- Python test suite passes cleanly (137/137 tests pass, exits 0).

---

## 5. Verification Method

1. **Standalone TypeScript WebGL Shader Stress Test**:
   ```powershell
   cd c:\wine_review_dataviz\frontend
   node --experimental-strip-types scripts/test_m3_webgl_shader_stress.ts
   ```
   *Expected Output*: `TEST SUMMARY: 28/28 tests passed (0 failed). VERDICT: APPROVE.`

2. **Automated Python Pytest Suite**:
   ```powershell
   cd c:\wine_review_dataviz
   python -m pytest tests/test_m3_webgl_buffers_and_shaders.py -v
   ```
   *Expected Output*: `16 passed in ~1.7s` (Exit code 0).

3. **Full Pytest Regression Suite**:
   ```powershell
   cd c:\wine_review_dataviz
   python -m pytest
   ```
   *Expected Output*: `137 passed in ~9.1s` (Exit code 0).

4. **Frontend Production Typecheck & Bundle**:
   ```powershell
   cd c:\wine_review_dataviz\frontend
   npm run build
   ```
   *Expected Output*: `built in ~1.9s`, 0 TypeScript errors, 0 Vite errors (Exit code 0).

5. **Invalidation Conditions**:
   - Modifying `InstancedWines.tsx` shader injection strings without matching uniform declarations.
   - Altering the score threshold from `92.0` in either shader or data pipeline.
   - Any change to `conicalLayout.ts` that introduces non-finite coordinates or alters the 160-unit bounding sphere.
