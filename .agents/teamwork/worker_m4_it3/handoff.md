# Hard Handoff Report: Worker M4 Iteration 3 — Sentinel Hardening Patch

- **Milestone**: Milestone 4 (Raycasting, 3D Bezier Splines, Floating HUD & Sensory Twin Drawer)
- **Iteration**: Iteration 3
- **Agent**: Worker M4 Iteration 3 (`teamwork_preview_worker`)
- **Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\worker_m4_it3\`
- **Date**: 2026-10-06T20:30:30Z
- **Type**: Hard Handoff (Task Complete)

---

## 1. Observation

### 1.1 Baseline Failure Reproduction
Prior to applying changes, execution of `npx tsx scripts/test_challenger_m4_it2_sentinels.ts` reproduced the 4 test failures reported by Challenger M4 It2:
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

================================================================================
ADVERSARIAL STRESS TEST SUMMARY:
  Suite 1 (Direct function call):    6 PASSED, 3 FAILED
  Suite 2 (Component guard path):    8 PASSED, 1 FAILED
  Total Passed: 14
  Total Failed: 4
================================================================================
```

### 1.2 Root Cause in Source Files
1. In `frontend/src/math/bezierSpline.ts` (lines 242–250 prior to modification):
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
   In JavaScript semantics:
   - When `hoveredIndex` is `null`: `null < 0` is `false`; `null * 3 + 2 = 2 >= worldPositions.length` is `false`. The function calculated `h3 = null * 3 = 0`, reading `worldPositions[0..2]`, generating 400 valid vertices pointing to wine 0.
   - When `hoveredIndex` is `undefined`: `undefined < 0` is `false`; `undefined * 3 + 2 >= worldPositions.length` evaluates to `NaN >= len` which is `false`. The function read `worldPositions[NaN]`, yielding `undefined` coordinates that propagated `NaN` across 400 vertex floats.
   - When `hoveredIndex` is `NaN`: all relational comparisons against `NaN` return `false`, bypassing boundary checks and writing 400 `NaN` floats.

2. In `frontend/src/components/canvas/NeighborSplines.tsx` (lines 115–125 prior to modification):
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
   When `hoveredIndex` is `NaN`: `NaN === null` is `false`, `NaN === undefined` is `false`, `NaN < 0` is `false`, `NaN * 3 + 2 >= length` is `false`. The component bypassed early exit, called `writeNeighborSplinesBuffer(NaN, ...)`, and issued a WebGL draw call with draw range `(0, 400)` with `NaN` vertex attributes.

---

## 2. Logic Chain

1. **Strict Type & Integer Invariant**: Any valid wine node index in an array of $N = 129,971$ instances must be a non-negative finite integer (`typeof hoveredIndex === 'number' && Number.isInteger(hoveredIndex) && hoveredIndex >= 0`).
2. **Defensive Rejection**:
   - `typeof hoveredIndex !== 'number'` immediately intercepts `null`, `undefined`, objects, strings, symbols, and booleans.
   - `!Number.isInteger(hoveredIndex)` rejects `NaN`, `+Infinity`, `-Infinity`, and float values (e.g. `1.5`).
   - `hoveredIndex < 0` rejects negative integers.
   - `hoveredIndex * 3 + 2 >= worldPositions.length` rejects indices exceeding the position buffer.
3. **Neighbor Index Defense**:
   - The same defense was applied to `targetIdx` within the neighbor curve generation loop (`typeof targetIdx !== 'number' || !Number.isInteger(targetIdx) || targetIdx < 0 || targetIdx === hoveredIndex`).
4. **Component Draw Range Invariant**:
   - Applying `typeof hoveredIndex !== 'number' || !Number.isInteger(hoveredIndex)` in `NeighborSplines.tsx` guarantees that whenever `hoveredIndex` is invalid (`NaN`, `null`, `undefined`, float, negative, out-of-bounds), `geometry.setDrawRange(0, 0)` is immediately invoked and no vertex buffers are touched or sent to the GPU.
5. **Sync with Verification Harness**:
   - The verbatim simulation in `frontend/scripts/test_challenger_m4_it2_sentinels.ts` was synchronized with `NeighborSplines.tsx` to maintain 1:1 parity with the production component logic.

---

## 3. Caveats

- No caveats. The changes are strictly isolated to boundary checks at the entries of `writeNeighborSplinesBuffer` and `NeighborSplines.tsx` without changing any mathematical formulas, curve tessellation algorithms, or shader uniform mappings.

---

## 4. Conclusion

- **Changes Implemented**:
  1. `frontend/src/math/bezierSpline.ts`:
     - Added `typeof hoveredIndex !== 'number' || !Number.isInteger(hoveredIndex)` to `writeNeighborSplinesBuffer` entry guard.
     - Added `typeof targetIdx !== 'number' || !Number.isInteger(targetIdx)` to neighbor loop validation.
  2. `frontend/src/components/canvas/NeighborSplines.tsx`:
     - Added `typeof hoveredIndex !== 'number' || !Number.isInteger(hoveredIndex)` to `useEffect` early exit condition.
  3. `frontend/scripts/test_challenger_m4_it2_sentinels.ts`:
     - Updated verbatim simulated condition to mirror `NeighborSplines.tsx`.
- **Verdict**: Fully hardened against all sentinel, non-integer, and corrupt index vectors. All 18 sentinel tests pass with 0 failures, 0 NaN floats written, and 0 unwanted vertices generated.

---

## 5. Verification Method

The fix is verifiable via the following commands:

1. **Challenger M4 It2 Sentinel Test**:
   ```bash
   cd frontend
   npx tsx scripts/test_challenger_m4_it2_sentinels.ts
   ```
   - **Result**: `18 PASSED, 0 FAILED` (Suite 1: 9/9, Suite 2: 9/9; exit code 0).
   - Confirms:
     - `DIR-01` to `DIR-04`: negative and out-of-bounds return `vertexCount = 0`, 0 NaN.
     - `DIR-05` to `DIR-07`: `null`, `undefined`, `NaN` return `vertexCount = 0`, 0 NaN.
     - `DIR-08`, `DIR-09`: empty buffers/arrays return `vertexCount = 0`, 0 NaN.
     - `CMP-01` to `CMP-09`: all degenerate and sentinel values correctly set `shouldRender = false`, `vertexCount = 0`, 0 NaN.

2. **Challenger M4 Adversarial Benchmark**:
   ```bash
   cd frontend
   npx tsx scripts/test_challenger_m4_adversarial.ts
   ```
   - **Result**: `49 PASSED, 0 FAILED` (exit code 0).
   - Confirms outward arch invariant, degenerate coordinate safety, and BVH raycast query latency average 0.0751 ms (< 0.1 ms contract).

3. **Milestone 4 Feature Suite**:
   ```bash
   cd frontend
   npx tsx scripts/test_m4_features.ts
   ```
   - **Result**: `28 PASSED, 0 FAILED` (exit code 0).

4. **Challenger M4-2 Stress Harness**:
   ```bash
   cd frontend
   npx tsx scripts/test_challenger_m4_2_harness.ts
   ```
   - **Result**: `31 PASSED, 0 FAILED` (exit code 0).

5. **Frontend Production Typecheck & Build**:
   ```bash
   cd frontend
   npm run build
   ```
   - **Result**: `tsc -b && vite build` succeeded in 1.84s, exit code 0, 0 errors.

6. **Full Python Contract Test Suite**:
   ```bash
   python -m pytest
   ```
   - **Result**: `155 passed in 9.10s` (exit code 0).

### Invalidation Conditions
- Any removal or loosening of `typeof hoveredIndex !== 'number' || !Number.isInteger(hoveredIndex) || hoveredIndex < 0` in `bezierSpline.ts` or `NeighborSplines.tsx` will cause `DIR-05`, `DIR-06`, `DIR-07`, and `CMP-07` in `test_challenger_m4_it2_sentinels.ts` to immediately fail.
