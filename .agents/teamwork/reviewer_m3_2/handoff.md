# Handoff Report: Reviewer M3-2 (3D Graphics & Mathematical Implementation)

**Milestone**: M3 (Features 10-14: Conical Geometry, InstancedMesh, Fresnel Spheres, Emissive Bloom)  
**Agent**: Reviewer M3-2 (Reviewer & Adversarial Critic)  
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\reviewer_m3_2\`  
**Date**: 2026-10-06  
**Type**: Hard Handoff (Task Complete)  
**Verdict**: **REQUEST_CHANGES**

---

## 1. Observation

1. **Build & Test Verification**:
   - `frontend` build executed via `npm run build`:
     ```
     > frontend@0.0.0 build
     > tsc -b && vite build
     vite v8.3.3 building client environment for production...
     transforming...
     ✓ 2458 modules transformed.
     dist/index.html                                  0.45 kB │ gzip:   0.29 kB
     dist/assets/binaryLoader.worker-PyJ6sQ1e.js      4.06 kB
     dist/assets/index-Y5JRGfvA.css                  23.13 kB │ gzip:   5.13 kB
     dist/assets/index-CGvyMj50.js                1,265.89 kB │ gzip: 348.86 kB
     ✓ built in 1.94s
     ```
     Exit code 0. Exactly 0 TypeScript errors and 0 Vite compilation errors.
   - Python test suite executed via `python -m pytest`:
     `121 passed in 10.72s`. 100% test pass rate with zero regressions.

2. **Mathematical Formulation Verification**:
   - `frontend/src/math/conicalLayout.ts`:
     - Parameters verified in `DEFAULT_CONICAL_CONFIG`: $H = 200.0, R_{\text{top}} = 85.0, R_{\text{bottom}} = 12.0, \gamma = 0.85, \theta = 137.5077^\circ$.
     - Parametric height: $t_c = (c + 0.5) / k$.
     - Cluster centers: $Y_c = -H/2 + t_c \cdot H, R_c = R_{\text{bottom}} + t_c^\gamma \cdot (R_{\text{top}} - R_{\text{bottom}}), \theta_c = c \cdot 137.5077^\circ \cdot (\pi / 180^\circ)$.
     - Center coordinates: $C_c = (R_c \cos \theta_c, Y_c, R_c \sin \theta_c)$.
     - World position calculation: $P_i = C_{\text{cluster}(i)} + 24.0 \cdot U_i$ correctly implemented in `computeWorldPositions` (lines 180-191).
     - Column-major affine matrix packing: correctly packed in `computeInstanceMatrices` (lines 207-244) with scale $1.0$ and translation $(P_{i,x}, P_{i,y}, P_{i,z})$.

3. **InstancedMesh Architecture**:
   - `frontend/src/components/canvas/InstancedWines.tsx`:
     - Single `THREE.InstancedMesh` rendering all 129,971 instances in 1 single draw call.
     - Low-poly geometry: `THREE.IcosahedronGeometry(0.35, 0)` (20 triangular faces per instance).
     - Instance colors: sommelier palette mapped per cluster ID attached to `mesh.instanceColor`.
     - GPU vertex shader uniform filtering: hides filtered instances by scaling geometry to $0.0$, yielding 0ms CPU latency.
     - Custom instanced buffer attributes: `aScore`, `aPrice`, `aCluster`, `aRegion`, `aInstanceId` safely cast to Float32Array.

4. **Cluster Boundary Spheres & Fresnel Shader**:
   - `frontend/src/components/canvas/ClusterSpheres.tsx`:
     - Shader material configured with `transparent: true`, `depthWrite: false`, `blending: AdditiveBlending`.
     - In `FRESNEL_FRAGMENT_SHADER` (line 77):
       `float NdotV = clamp(dot(normal, viewDir), 0.0, 1.0);`
       `float fresnel = pow(1.0 - NdotV, uFresnelPower);`
     - In mesh material (line 191):
       `side={THREE.DoubleSide}`

5. **Emissive Bloom Configuration (Feature 14)**:
   - `frontend/src/components/canvas/InstancedWines.tsx` (lines 344-349):
     ```glsl
     if (vScore >= 92.0) {
       float scoreGlow = clamp((vScore - 91.0) / 9.0, 0.0, 1.0);
       gl_FragColor.rgb += vec3(0.9, 0.75, 0.25) * (scoreGlow * 0.45);
     }
     ```
   - `frontend/src/components/canvas/WineScene.tsx` (line 108):
     ```tsx
     <Bloom
       luminanceThreshold={1.0} // Strictly isolates HDR colors > 1.0 (92+ point wines)
       ...
     />
     ```

---

## 2. Logic Chain

1. **Integrity Check**:
   - Source code was inspected for hardcoded outputs, fake implementations, or bypassed logic. None were found. The binary loader, Web Worker, mathematical layout, TypedArray views, and Three.js components are fully functioning implementations.

2. **Critical Flaw in Fresnel Shader Back-Hemisphere Rendering**:
   - In `ClusterSpheres.tsx`, `side={THREE.DoubleSide}` is specified.
   - For all triangles on the rear hemisphere of each boundary sphere, the surface normal points away from the camera in view space ($normal \cdot viewDir < 0$).
   - `clamp(dot(normal, viewDir), 0.0, 1.0)` clamps negative dot products to `0.0`.
   - Consequently, $1.0 - NdotV = 1.0$, forcing $fresnel = 1.0$ across the **entire rear hemisphere**.
   - Because `depthWrite: false` and `blending: AdditiveBlending` are active, every fragment on the rear hemisphere adds full rim-glow color across the entire circular silhouette disk.
   - Therefore, the center of the sphere is **not transparent** when viewed from the outside; it is filled with additive color from the back hemisphere. This directly violates the requirement: "transparency at center, rim glow".

3. **Critical Disconnect in Feature 14 Emissive Bloom**:
   - `WineScene.tsx` configures postprocessing Bloom with `luminanceThreshold = 1.0`.
   - In `InstancedWines.tsx`, wines with score $\ge 92$ receive an additive fragment boost of `vec3(0.9, 0.75, 0.25) * (scoreGlow * 0.45)`.
   - For a 92-point wine, $scoreGlow = (92 - 91) / 9 = 0.111$, which adds only $\approx 0.045$ to the red channel and $0.038$ to the green channel.
   - For a 100-point wine, $scoreGlow = 1.0$, which adds at most $0.405$ to red and $0.338$ to green.
   - With base shaded diffuse colors in $[0.1, 0.4]$, the total fragment color luminance almost never exceeds $0.7 \sim 0.8$.
   - Because `luminanceThreshold = 1.0`, any fragment with luminance $\le 1.0$ is completely discarded by the bloom threshold pass ($L - 1.0 \le 0$).
   - As a result, virtually none of the 22,276 premier wines ($\ge 92$ points) actually bloom in the post-processing pass, causing Feature 14 to fail visually.

---

## 3. Caveats

- The pipeline tests (`pytest`) and frontend typecheck (`tsc -b && vite build`) pass with 0 errors because these issues are visual/shader logic defects that cannot be caught by TypeScript compiler or Python contract tests alone.
- Both issues have simple, well-defined fixes that require only minor edits to `ClusterSpheres.tsx`, `InstancedWines.tsx`, and/or `WineScene.tsx`.

---

## 4. Conclusion & Findings

### Review Summary
**Verdict**: **REQUEST_CHANGES**

### Findings

#### [Major] Finding 1: Fresnel Center Opacity Due to `DoubleSide` Back-Hemisphere Clamping
- **What**: Cluster boundary spheres render with an opaque/additive glowing disk in their center rather than a transparent center.
- **Where**: `frontend/src/components/canvas/ClusterSpheres.tsx`, lines 77 and 191.
- **Why**: `side={THREE.DoubleSide}` causes the rear hemisphere to be rasterized. Since the outward normal on the rear hemisphere points away from the camera ($N \cdot V < 0$), `clamp(dot(normal, viewDir), 0.0, 1.0)` clamps to $0.0$, making $fresnel = 1.0$ across the whole rear hemisphere. Under additive blending, this illuminates the entire center of the sphere.
- **Suggestion**:
  - Preferred fix: Change `side={THREE.DoubleSide}` to `side={THREE.FrontSide}` on line 191.
  - Alternative fix: If double-sided rendering is desired, compute $N \cdot V$ using absolute value:
    `float NdotV = abs(dot(normal, viewDir));`
    or invert normals for back faces using `gl_FrontFacing`.

#### [Major] Finding 2: 92+ Point Emissive Bloom Never Triggers Bloom Pass
- **What**: 92+ point wines do not exhibit the intended emissive bloom aura.
- **Where**: `frontend/src/components/canvas/InstancedWines.tsx` (lines 344-348) and `frontend/src/components/canvas/WineScene.tsx` (line 108).
- **Why**: `luminanceThreshold` is set to $1.0$, but `InstancedWines.tsx` only adds $(scoreGlow \times 0.45)$ in LDR color space. Total fragment luminance remains well below $1.0$, so the Bloom effect clips out all 92+ point wines.
- **Suggestion**:
  - Boost fragment emission into genuine HDR space in `InstancedWines.tsx`:
    `gl_FragColor.rgb += vec3(1.6, 1.3, 0.4) * (0.4 + 0.6 * scoreGlow);`
  - AND/OR lower `luminanceThreshold` in `WineScene.tsx` to `0.8` (or `0.85`) with `luminanceSmoothing={0.2}`.

#### [Minor] Finding 3: Initial Camera Framing
- **What**: Initial camera position $[0, 25, 270]$ at $45^\circ$ FOV produces a vertical visible frustum of $\approx 224$ units at origin, while the grape bunch with cluster padding spans $\approx 248$ units vertically ($[-124, 124]$).
- **Where**: `frontend/src/components/canvas/WineScene.tsx`, line 153.
- **Why**: Top and bottom cluster tips may touch or exceed the initial viewport boundary before user zooms.
- **Suggestion**: Change `initialCameraPosition` to $[0, 25, 320]$.

---

## 5. Adversarial Challenge Report

### Overall Risk Assessment: MEDIUM

### Stress-Test Scenarios

| Scenario | Expected Behavior | Actual Behavior | Result |
|---|---|---|---|
| Camera outside cluster sphere viewing through center | Internal 130k points clearly visible with transparent sphere interior ($\alpha \approx 0.035$) | Back hemisphere produces $fresnel = 1.0$ additive disk, clouding center points | **FAIL** (Finding 1) |
| Premier wine ($\ge 92$ pts) rendered through Bloom pass | Luminous golden bloom aura around premier wines | Fragment luminance $< 1.0$, filtered out by Bloom pass; no glow visible | **FAIL** (Finding 2) |
| Dynamic $k$ cluster scaling ($k \in [8, 20]$) | Conical spiral gracefully scales centers without overlapping | Formula $(c + 0.5) / k$ scales smoothly across arbitrary $k$ | **PASS** |
| GPU Uniform Filtering with slider dragging | Filtered instances collapse to 0 size with 0ms CPU latency | Vertices scale by 0.0 in vertex shader; zero-area triangles dropped | **PASS** |
| Memory allocation during 130k matrix updates | Zero garbage collector pauses | Flat Float32Array packed directly without THREE.Matrix4 allocations | **PASS** |

---

## 6. Verification Method

1. **Verify Builds & Python Tests**:
   ```powershell
   cd c:\wine_review_dataviz\frontend
   npm run build
   cd c:\wine_review_dataviz
   python -m pytest
   ```
2. **Inspect Fixes for Findings 1 & 2**:
   - Check `frontend/src/components/canvas/ClusterSpheres.tsx`: verify `side={THREE.FrontSide}` or `abs(dot(normal, viewDir))` is used.
   - Check `frontend/src/components/canvas/InstancedWines.tsx` and `WineScene.tsx`: verify fragment emission values push luminance above `luminanceThreshold`.
