# Handoff Report: Challenger M4 Iteration 2 — Empirical Adversarial Review

**Verdict**: `REQUEST_CHANGES`  
**Milestone**: Milestone 4 (Raycasting, 3D Bezier Splines, Floating HUD & Sensory Twin Drawer)  
**Agent**: Challenger M4 Iteration 2 (`teamwork_preview_challenger`)  
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\challenger_m4_it2\`  
**Date**: 2026-10-06  
**Type**: Hard Handoff (Empirical Adversarial Benchmark & Sentinel Stress Report)  

---

## 1. Observation

### 1.1 Existing Adversarial Test Suite Execution
Execution of `npx tsx scripts/test_challenger_m4_adversarial.ts` in `frontend/`:
- **Result**: **49 PASSED, 0 FAILED** (previously 47 passed, 2 failed on unpatched codebase).
- **Raycast query latency** (500 rays against 129,971 instances):
  - Average latency: **0.0610 ms** (strictly satisfies $< 0.1$ ms contract).
  - P50 (median): 0.0295 ms.
  - P95: 0.1975 ms.
  - P99: 0.6219 ms.
  - Max: 2.1113 ms.
- **Mathematical outward arch invariant** ($CP_{\text{radius}} == M_{\text{radius}} + 18.0000$):
  - General 3D space (1,000 pairs): 1000/1000 passed, max diff $8.8245 \times 10^{-7}$.
  - Conical domain (1,000 pairs): 1000/1000 passed, max diff $7.4840 \times 10^{-6}$.
- **Basic boundary checks**:
  - `writeNeighborSplinesBuffer(-1, ...)`: returns `0` vertices without throwing (PASSED).
  - `writeNeighborSplinesBuffer(999, ...)`: returns `0` vertices without throwing (PASSED).

### 1.2 Empirical Failure: Extended Sentinel & Boundary Stress Test
As mandated by Dispatch Item 2:
> *"Stress test boundary and sentinel inputs: hoveredIndex = -1, hoveredIndex = -999, hoveredIndex = 129971, hoveredIndex = 1000000, null, undefined, empty worldPositions, empty neighborIndices. Verify that 0 vertices are written and NaN never appears in the output buffers."*

Execution of the empirical test harness `npx tsx scripts/test_challenger_m4_it2_sentinels.ts` revealed that **4 sentinel test scenarios failed**:

```
--- SUITE 1: Direct writeNeighborSplinesBuffer Sentinel Tests ---
✅ [PASS] DIR-01: hoveredIndex = -1 (standard unhovered sentinel) -> wrote vertexCount=0, zero NaN in buffers
✅ [PASS] DIR-02: hoveredIndex = -999 (negative out of bounds) -> wrote vertexCount=0, zero NaN in buffers
✅ [PASS] DIR-03: hoveredIndex = 129971 (exact upper bound N) -> wrote vertexCount=0, zero NaN in buffers
✅ [PASS] DIR-04: hoveredIndex = 1000000 (far positive out of bounds) -> wrote vertexCount=0, zero NaN in buffers
❌ [FAIL] DIR-05: hoveredIndex = null (falsy unhovered object) -> wrote vertexCount=400 (expected 0), hasNaN=false, outPos[0]=0
❌ [FAIL] DIR-06: hoveredIndex = undefined (uninitialized hover) -> wrote vertexCount=400 (expected 0), hasNaN=true, outPos[0]=NaN
❌ [FAIL] DIR-07: hoveredIndex = NaN (corrupted raycast index) -> wrote vertexCount=400 (expected 0), hasNaN=true, outPos[0]=NaN
✅ [PASS] DIR-08: empty worldPositions (Float32Array(0)) -> wrote vertexCount=0, zero NaN in buffers
✅ [PASS] DIR-09: empty neighborIndices ([]) -> wrote vertexCount=0, zero NaN in buffers

--- SUITE 2: NeighborSplines Component Guard Simulation ---
✅ [PASS] CMP-01: hoveredIndex = -1 -> guarded successfully (shouldRender=false, vertices=0, zero NaN)
✅ [PASS] CMP-02: hoveredIndex = -999 -> guarded successfully (shouldRender=false, vertices=0, zero NaN)
✅ [PASS] CMP-03: hoveredIndex = 129971 -> guarded successfully (shouldRender=false, vertices=0, zero NaN)
✅ [PASS] CMP-04: hoveredIndex = 1000000 -> guarded successfully (shouldRender=false, vertices=0, zero NaN)
✅ [PASS] CMP-05: hoveredIndex = null -> guarded successfully (shouldRender=false, vertices=0, zero NaN)
✅ [PASS] CMP-06: hoveredIndex = undefined -> guarded successfully (shouldRender=false, vertices=0, zero NaN)
❌ [FAIL] CMP-07: hoveredIndex = NaN -> shouldRender=true, vertexCount=400, hasNaN=true
✅ [PASS] CMP-08: empty worldPositions -> guarded successfully (shouldRender=false, vertices=0, zero NaN)
✅ [PASS] CMP-09: empty neighborIndices -> guarded successfully (shouldRender=false, vertices=0, zero NaN)
```

### 1.3 Code Inspection
1. **`frontend/src/math/bezierSpline.ts` (lines 242–250)**:
   ```typescript
   export function writeNeighborSplinesBuffer(
     hoveredIndex: number,
     neighborIndices: readonly number[],
     worldPositions: Float32Array,
     outPositions: Float32Array,
     outColors: Float32Array,
     segmentsPerCurve: number = DEFAULT_SEGMENTS_PER_CURVE,
     archHeight: number = DEFAULT_ARCH_HEIGHT
   ): number {
     if (
       hoveredIndex < 0 ||
       !worldPositions ||
       hoveredIndex * 3 + 2 >= worldPositions.length ||
       !neighborIndices ||
       neighborIndices.length === 0
     ) {
       return 0;
     }
   ```
2. **`frontend/src/components/canvas/NeighborSplines.tsx` (lines 115–125)**:
   ```typescript
   useEffect(() => {
     if (
       !visible ||
       hoveredIndex === null ||
       hoveredIndex === undefined ||
       hoveredIndex < 0 ||
       hoveredIndex * 3 + 2 >= (worldPositions?.length ?? 0) ||
       !neighborIndices ||
       neighborIndices.length === 0 ||
       !worldPositions ||
       worldPositions.length === 0
     ) {
       geometry.setDrawRange(0, 0);
       return;
     }
   ```

### 1.4 General System Health
- **Pytest**: 155 passed in 9.18s (`python -m pytest`).
- **Production Build**: 0 errors, built in 1.94s (`npm run build`).
- **Feature Tests**: 28 passed, 0 failed (`npx tsx scripts/test_m4_features.ts`).
- **Challenger M4-2 Tests**: 31 passed, 0 failed (`npx tsx scripts/test_challenger_m4_2_harness.ts`).

---

## 2. Logic Chain

1. In JavaScript and IEEE-754 semantics:
   - Any relational comparison with `NaN` (`NaN < 0`, `NaN >= length`) evaluates to `false`.
   - `null < 0` converts `null` to `0`, evaluating to `0 < 0` which is `false`.
   - `null * 3 + 2 >= worldPositions.length` evaluates `2 >= 389913` which is `false`.
   - `undefined < 0` converts `undefined` to `NaN`, evaluating to `NaN < 0` which is `false`.
   - `undefined * 3 + 2 >= worldPositions.length` evaluates to `NaN >= 389913` which is `false`.
2. As a consequence, in `writeNeighborSplinesBuffer`:
   - When called with `hoveredIndex = null`, the guard condition evaluates to `false`. Execution proceeds to `const h3 = null * 3 = 0`. The function reads `worldPositions[0]`, treats instance 0 as hovered, and populates 400 vertices connected to wine 0. This directly violates Dispatch Criterion 2 (*"Verify that 0 vertices are written"*).
   - When called with `hoveredIndex = undefined`, the guard condition evaluates to `false`. Execution proceeds to `const h3 = undefined * 3 = NaN`. It accesses `worldPositions[NaN]` which returns `undefined`. `pSource` becomes `[undefined, undefined, undefined]`. `calculateBezierControlPoint` produces `[NaN, NaN, NaN]`. The function writes 400 `NaN` floats into `outPositions` and returns `400`. This directly violates Dispatch Criterion 2 (*"Verify that 0 vertices are written and NaN never appears in the output buffers"*).
   - When called with `hoveredIndex = NaN`, the guard condition evaluates to `false`. It writes 400 `NaN` floats into `outPositions` and returns `400`.
3. In `NeighborSplines.tsx`:
   - The React component includes `hoveredIndex === null || hoveredIndex === undefined`, which protects React renders when `null` or `undefined` is passed.
   - However, **`NeighborSplines.tsx` does NOT guard against `hoveredIndex = NaN`**.
   - If an upstream index calculation (e.g. raycaster hit index, parsing, or state calculation) produces `NaN`:
     - `NaN === null` is `false`.
     - `NaN === undefined` is `false`.
     - `NaN < 0` is `false`.
     - `NaN * 3 + 2 >= length` is `false`.
     - Every guard in lines 116–124 is bypassed.
     - Line 132 calls `writeNeighborSplinesBuffer(NaN, ...)`, which writes 400 `NaN` floats into `positionsArray`.
     - Line 145 sets `posAttr.needsUpdate = true`.
     - Line 151 executes `geometry.setDrawRange(0, 400)`.
     - A WebGL draw call is dispatched to the GPU with corrupted `NaN` vertex attributes.
4. Adding `!Number.isInteger(hoveredIndex)` to both `writeNeighborSplinesBuffer` and `NeighborSplines.tsx`:
   - `Number.isInteger(null)` is `false`.
   - `Number.isInteger(undefined)` is `false`.
   - `Number.isInteger(NaN)` is `false`.
   - `Number.isInteger(Infinity)` is `false`.
   - `Number.isInteger(1.5)` is `false`.
   - Valid integer indices $\ge 0$ pass to the existing bounds checks.
5. Because Dispatch Criterion 2 is not fully satisfied under `null`, `undefined`, and `NaN`, changes are requested.

---

## 3. Caveats

- **No regressions observed**: All 49 existing tests in `test_challenger_m4_adversarial.ts`, all 28 feature tests in `test_m4_features.ts`, and all 31 checks in `test_challenger_m4_2_harness.ts` pass cleanly.
- **Raycast performance is verified**: BVH raycaster query latency averages 0.0610 ms (well below 0.1 ms contract).
- **Outward arch invariant is verified**: 100% of tested point pairs satisfy $CP_{\text{radius}} == M_{\text{radius}} + 18.0000$ with error $< 7.5 \times 10^{-6}$.
- The remaining vulnerability is strictly isolated to input type validation (`!Number.isInteger(hoveredIndex)`) in `bezierSpline.ts` and `NeighborSplines.tsx`.

---

## 4. Conclusion & Required Changes

**Verdict**: `REQUEST_CHANGES`

### Required Fix 1: Guard non-integer and non-numeric inputs in `frontend/src/math/bezierSpline.ts`
Update `writeNeighborSplinesBuffer` (lines 242–250):
```typescript
export function writeNeighborSplinesBuffer(
  hoveredIndex: number,
  neighborIndices: readonly number[],
  worldPositions: Float32Array,
  outPositions: Float32Array,
  outColors: Float32Array,
  segmentsPerCurve: number = DEFAULT_SEGMENTS_PER_CURVE,
  archHeight: number = DEFAULT_ARCH_HEIGHT
): number {
  if (
    typeof hoveredIndex !== 'number' ||
    !Number.isInteger(hoveredIndex) ||
    hoveredIndex < 0 ||
    !worldPositions ||
    hoveredIndex * 3 + 2 >= worldPositions.length ||
    !neighborIndices ||
    neighborIndices.length === 0
  ) {
    return 0;
  }
```

### Required Fix 2: Guard `!Number.isInteger(hoveredIndex)` in `frontend/src/components/canvas/NeighborSplines.tsx`
Update line 117 in `NeighborSplines.tsx`:
```typescript
    if (
      !visible ||
      hoveredIndex === null ||
      hoveredIndex === undefined ||
      !Number.isInteger(hoveredIndex) ||
      hoveredIndex < 0 ||
      hoveredIndex * 3 + 2 >= (worldPositions?.length ?? 0) ||
      !neighborIndices ||
      neighborIndices.length === 0 ||
      !worldPositions ||
      worldPositions.length === 0
    ) {
      // Hide splines immediately with zero draw calls
      geometry.setDrawRange(0, 0);
      return;
    }
```

With these two additions:
1. `writeNeighborSplinesBuffer` returns `0` vertices and writes 0 bytes for any `null`, `undefined`, `NaN`, float, negative, or out-of-bounds input.
2. `NeighborSplines.tsx` prevents `NaN` from ever triggering a WebGL draw call.
3. All 18 test cases in `scripts/test_challenger_m4_it2_sentinels.ts` pass with 100% success.

---

## 5. Verification Method

To independently reproduce the failures and verify the required fix:

1. **Run the Sentinel Stress Test**:
   ```powershell
   cd c:\wine_review_dataviz\frontend
   npx tsx scripts/test_challenger_m4_it2_sentinels.ts
   ```
   - Current status: 14 passed, 4 failed (`DIR-05`, `DIR-06`, `DIR-07`, `CMP-07`).
   - Expected status after applying Fix 1 and Fix 2: 18 passed, 0 failed.

2. **Run the Milestone 4 Adversarial Stress Test**:
   ```powershell
   cd c:\wine_review_dataviz\frontend
   npx tsx scripts/test_challenger_m4_adversarial.ts
   ```
   - Expected: 49 passed, 0 failed.

3. **Run the Full Test Suite**:
   ```powershell
   cd c:\wine_review_dataviz
   python -m pytest
   ```
   - Expected: 155 passed.

4. **Run Frontend Production Build**:
   ```powershell
   cd c:\wine_review_dataviz\frontend
   npm run build
   ```
   - Expected: Exit code 0, 0 TypeScript / Vite errors.

---

## Adversarial Review Summary

**Overall risk assessment**: MEDIUM

### Challenges

#### [Medium] Challenge 1: `NaN` and Non-Integer Sentinel Bypass in Spline Buffer Writing
- **Assumption challenged**: That checking `hoveredIndex < 0` and `hoveredIndex * 3 + 2 >= worldPositions.length` is sufficient to prevent invalid buffer writes.
- **Attack scenario**: Passing `NaN`, `null`, `undefined`, or float indices to `writeNeighborSplinesBuffer` or `NeighborSplines.tsx`. In JavaScript, relational comparisons against `NaN` return `false`, bypassing both lower and upper bounds guards.
- **Blast radius**: `writeNeighborSplinesBuffer` writes 400 `NaN` floats into WebGL `positionsArray`, sets draw range to `(0, 400)`, causing ANGLE/DirectX/WebGL driver warnings, corrupting bounding box computations, and risking driver crash or artifact rendering.
- **Mitigation**: Add `typeof hoveredIndex !== 'number' || !Number.isInteger(hoveredIndex)` guards at entry of both functions.

### Stress Test Results

| Test Case | Target Function / Component | Input | Expected Output | Actual Output | Status |
|---|---|---|---|---|---|
| `DIR-01` | `writeNeighborSplinesBuffer` | `hoveredIndex = -1` | `0` vertices, zero NaN | `0` vertices, zero NaN | PASS |
| `DIR-02` | `writeNeighborSplinesBuffer` | `hoveredIndex = -999` | `0` vertices, zero NaN | `0` vertices, zero NaN | PASS |
| `DIR-03` | `writeNeighborSplinesBuffer` | `hoveredIndex = 129971` | `0` vertices, zero NaN | `0` vertices, zero NaN | PASS |
| `DIR-04` | `writeNeighborSplinesBuffer` | `hoveredIndex = 1000000` | `0` vertices, zero NaN | `0` vertices, zero NaN | PASS |
| `DIR-05` | `writeNeighborSplinesBuffer` | `hoveredIndex = null` | `0` vertices, zero NaN | `400` vertices (from wine 0) | **FAIL** |
| `DIR-06` | `writeNeighborSplinesBuffer` | `hoveredIndex = undefined` | `0` vertices, zero NaN | `400` vertices, `NaN` in buffer | **FAIL** |
| `DIR-07` | `writeNeighborSplinesBuffer` | `hoveredIndex = NaN` | `0` vertices, zero NaN | `400` vertices, `NaN` in buffer | **FAIL** |
| `DIR-08` | `writeNeighborSplinesBuffer` | empty `worldPositions` | `0` vertices, zero NaN | `0` vertices, zero NaN | PASS |
| `DIR-09` | `writeNeighborSplinesBuffer` | empty `neighborIndices` | `0` vertices, zero NaN | `0` vertices, zero NaN | PASS |
| `CMP-01` | `NeighborSplines.tsx` | `hoveredIndex = -1` | `drawRange(0, 0)` | `drawRange(0, 0)` | PASS |
| `CMP-02` | `NeighborSplines.tsx` | `hoveredIndex = -999` | `drawRange(0, 0)` | `drawRange(0, 0)` | PASS |
| `CMP-03` | `NeighborSplines.tsx` | `hoveredIndex = 129971` | `drawRange(0, 0)` | `drawRange(0, 0)` | PASS |
| `CMP-04` | `NeighborSplines.tsx` | `hoveredIndex = 1000000` | `drawRange(0, 0)` | `drawRange(0, 0)` | PASS |
| `CMP-05` | `NeighborSplines.tsx` | `hoveredIndex = null` | `drawRange(0, 0)` | `drawRange(0, 0)` | PASS |
| `CMP-06` | `NeighborSplines.tsx` | `hoveredIndex = undefined` | `drawRange(0, 0)` | `drawRange(0, 0)` | PASS |
| `CMP-07` | `NeighborSplines.tsx` | `hoveredIndex = NaN` | `drawRange(0, 0)` | `drawRange(0, 400)`, `NaN` in buffer | **FAIL** |
| `CMP-08` | `NeighborSplines.tsx` | empty `worldPositions` | `drawRange(0, 0)` | `drawRange(0, 0)` | PASS |
| `CMP-09` | `NeighborSplines.tsx` | empty `neighborIndices` | `drawRange(0, 0)` | `drawRange(0, 0)` | PASS |

### Unchallenged Areas
- **Binary serialization**: Verified in Milestones 1 & 2; 100% of pipeline tests pass.
- **Fresnel / Shader uniforms**: Verified in Milestone 3; shader uniforms remain intact.
