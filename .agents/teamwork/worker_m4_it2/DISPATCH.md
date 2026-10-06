# Dispatch: Worker M4 (Iteration 2 — Hardening Patch)

## Identity
- Role: Milestone 4 Hardening Worker
- Type: teamwork_preview_worker
- Working directory: c:\wine_review_dataviz\.agents\teamwork\worker_m4_it2
- Parent: Project Orchestrator Gen 3 (conv ID: 0ed00715-170f-4347-8ead-76b2da2d7d2d)

## Mission
Apply the targeted hardening patch identified by Challenger M4 1 to eliminate the `NaN` buffer injection vulnerability when `hoveredIndex < 0` or out-of-bounds:
1. In `frontend/src/math/bezierSpline.ts`, add boundary validation at the top of `writeNeighborSplinesBuffer`:
   ```typescript
   if (
     hoveredIndex < 0 ||
     hoveredIndex * 3 + 2 >= worldPositions.length ||
     !neighborIndices ||
     neighborIndices.length === 0
   ) {
     return 0;
   }
   ```
2. In `frontend/src/components/canvas/NeighborSplines.tsx`, update line 117 to guard negative or out-of-bounds `hoveredIndex`:
   ```typescript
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
3. Run verification:
   - `npm run build` in `frontend/` (0 errors)
   - `python -m pytest` in `c:\wine_review_dataviz` (all 155 tests pass)
   - `npx tsx scripts/test_challenger_m4_adversarial.ts` in `frontend/` (all 49/49 pass)
   - `npx tsx scripts/test_m4_features.ts` in `frontend/` (28/28 pass)
4. Write report to `c:\wine_review_dataviz\.agents\teamwork\worker_m4_it2\handoff.md`.

## Exclusive File Ownership
- `frontend/src/math/bezierSpline.ts`
- `frontend/src/components/canvas/NeighborSplines.tsx`

## Authoritative Inputs
- Challenger M4 1 Handoff: c:\wine_review_dataviz\.agents\teamwork\challenger_m4_1\handoff.md
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master Plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md

## Mandatory Integrity Warning
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.


## 2026-10-06T20:13:10Z
You are Worker M4 Iteration 2.
Read your dispatch file at c:\wine_review_dataviz\.agents\teamwork\worker_m4_it2\DISPATCH.md.
Authoritative inputs:
- Challenger M4 1 report: c:\wine_review_dataviz\.agents\teamwork\challenger_m4_1\handoff.md
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md

Your mission:
Apply the targeted boundary guards in frontend/src/math/bezierSpline.ts and frontend/src/components/canvas/NeighborSplines.tsx as detailed in DISPATCH.md and Challenger M4 1's handoff to prevent NaN injection when hoveredIndex is negative or out-of-bounds.

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Verification:
- Run `npm run build` in frontend/ (tsc -b && vite build)
- Run `python -m pytest` in c:\wine_review_dataviz
- Run `npx tsx scripts/test_challenger_m4_adversarial.ts` in frontend/ (assert all 49 pass)
- Run `npx tsx scripts/test_m4_features.ts` in frontend/
- Write handoff to c:\wine_review_dataviz\.agents\teamwork\worker_m4_it2\handoff.md.
