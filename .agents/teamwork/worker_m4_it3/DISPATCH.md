# Dispatch: Worker M4 Iteration 3 — Sentinel Hardening Patch

## Identity & Role
- **Agent**: Worker M4 Iteration 3 (`teamwork_preview_worker`)
- **Role**: Milestone 4 Hardening Worker
- **Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\worker_m4_it3\`
- **Parent**: Project Orchestrator Gen 3 (`0ed00715-170f-4347-8ead-76b2da2d7d2d`)

## Context & Objectives
In Milestone 4 Iteration 2, Challenger M4 It2 empirically demonstrated that passing `null`, `undefined`, or `NaN` (or non-integer numbers) to `writeNeighborSplinesBuffer` and `NeighborSplines.tsx` bypassed standard `< 0` inequality checks (because in IEEE-754 / JS, `null < 0` is false, `undefined < 0` is false, and `NaN < 0` is false).
This caused `writeNeighborSplinesBuffer(null)` to write 400 vertices connected to wine 0, and `writeNeighborSplinesBuffer(undefined)` / `writeNeighborSplinesBuffer(NaN)` to write 400 `NaN` floats into WebGL buffers!
Additionally, `NeighborSplines.tsx` did not guard against `NaN`, allowing an unvalidated `NaN` hit index to issue a WebGL draw call with corrupted vertices.

## Assigned Tasks
1. **Patch `frontend/src/math/bezierSpline.ts`**:
   In `writeNeighborSplinesBuffer`, add `typeof hoveredIndex !== 'number' || !Number.isInteger(hoveredIndex)` to the guard condition:
   ```typescript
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

2. **Patch `frontend/src/components/canvas/NeighborSplines.tsx`**:
   In the `useEffect` hook, ensure `hoveredIndex` is validated with `typeof hoveredIndex !== 'number' || !Number.isInteger(hoveredIndex)`:
   ```typescript
   if (
     !visible ||
     hoveredIndex === null ||
     hoveredIndex === undefined ||
     typeof hoveredIndex !== 'number' ||
     !Number.isInteger(hoveredIndex) ||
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

3. **Mandatory Integrity Warning**:
   DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

4. **Verification Requirements**:
   - Run `npx tsx scripts/test_challenger_m4_it2_sentinels.ts` in `frontend/` — all 18 tests MUST pass with 0 failures!
   - Run `npx tsx scripts/test_challenger_m4_adversarial.ts` in `frontend/` — all 49 tests MUST pass!
   - Run `npx tsx scripts/test_m4_features.ts` in `frontend/` — all 28 tests MUST pass!
   - Run `npm run build` in `frontend/` (`tsc -b && vite build`) — must exit code 0, 0 errors!
   - Run `python -m pytest` in repository root — all 155 tests MUST pass!

5. **Deliverable**:
   Write a comprehensive Hard Handoff report to:
   `c:\wine_review_dataviz\.agents\teamwork\worker_m4_it3\handoff.md`


## 2026-10-06T20:25:20Z
[Message] timestamp=2026-10-06T20:25:20Z sender=0ed00715-170f-4347-8ead-76b2da2d7d2d priority=MESSAGE_PRIORITY_HIGH content=You are Worker M4 Iteration 3.
Read your dispatch file at c:\wine_review_dataviz\.agents\teamwork\worker_m4_it3\DISPATCH.md.
Authoritative inputs:
- Challenger M4 It2 report: c:\wine_review_dataviz\.agents\teamwork\challenger_m4_it2\handoff.md
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md

Your mission:
Apply the targeted sentinel and non-integer boundary guards in frontend/src/math/bezierSpline.ts and frontend/src/components/canvas/NeighborSplines.tsx as detailed in DISPATCH.md and Challenger M4 It2's handoff to prevent NaN injection and invalid wine 0 buffer generation when hoveredIndex is null, undefined, NaN, float, or negative.

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Verification:
- Run `npx tsx scripts/test_challenger_m4_it2_sentinels.ts` in frontend/ (assert all 18/18 pass)
- Run `npx tsx scripts/test_challenger_m4_adversarial.ts` in frontend/ (assert all 49/49 pass)
- Run `npx tsx scripts/test_m4_features.ts` in frontend/ (assert all 28/28 pass)
- Run `npm run build` in frontend/ (tsc -b && vite build exits 0)
- Run `python -m pytest` in c:\wine_review_dataviz (assert all 155 pass)
- Write your hard handoff report to c:\wine_review_dataviz\.agents\teamwork\worker_m4_it3\handoff.md.
