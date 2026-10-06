# Dispatch: Worker M4

## Identity
- Role: Milestone 4 Implementation Worker
- Type: teamwork_preview_worker
- Working directory: c:\wine_review_dataviz\.agents\teamwork\worker_m4
- Parent: Project Orchestrator Gen 3 (conv ID: 0ed00715-170f-4347-8ead-76b2da2d7d2d)

## Mission & Scope
Implement Milestone 4 (Features 15–19):
- Feature 15: Fast BVH & Two-Phase Hover Raycasting (<0.1ms).
- Feature 16: Outward-arched 3D Quadratic Bezier Splines to 5 sensory twin neighbors.
- Feature 17: Floating Control HUD with dual price/score sliders and region selector.
- Feature 18: GPU vertex shader uniform filtering for instant 0ms CPU latency.
- Feature 19: Sensory Twin & Budget Dupe Drawer with bidirectional 3D inspection.

## Authoritative Inputs
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master Plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- Test Manifest: c:\wine_review_dataviz\TEST_READY.md
- Explorer M4 1 Report & Proposed Files:
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\handoff.md
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\proposed_bezierSpline.ts
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\proposed_NeighborSplines.tsx
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\proposed_bvhRaycast.ts
- Explorer M4 2 Report: c:\wine_review_dataviz\.agents\teamwork\explorer_m4_2\handoff.md
- Explorer M4 3 Report: c:\wine_review_dataviz\.agents\teamwork\explorer_m4_3\handoff.md

## Exclusive File Ownership
You own and may create or modify the following files in `frontend/src/`:
- `frontend/src/lib/utils.ts`
- `frontend/src/math/bezierSpline.ts`
- `frontend/src/math/bvhRaycast.ts`
- `frontend/src/components/canvas/NeighborSplines.tsx`
- `frontend/src/components/overlay/ControlHUD.tsx`
- `frontend/src/components/overlay/FilterSliders.tsx`
- `frontend/src/components/overlay/RegionSelector.tsx`
- `frontend/src/components/overlay/WineDetailsDrawer.tsx`
- `frontend/src/components/canvas/InstancedWines.tsx`
- `frontend/src/components/canvas/WineScene.tsx`
- `frontend/src/App.tsx`

## Mandatory Integrity Warning
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

## Verification Requirements
1. Run `npm run build` in `frontend/` (`tsc -b && vite build`). Must compile cleanly with 0 errors.
2. Run `python -m pytest` in `c:\wine_review_dataviz`. All 147 test cases must pass with 0 regressions.
3. Document all implementation details, commands, and verification outputs in `c:\wine_review_dataviz\.agents\teamwork\worker_m4\handoff.md`.


## 2026-10-06T19:50:42Z
You are Worker M4.
Read your dispatch file at c:\wine_review_dataviz\.agents\teamwork\worker_m4\DISPATCH.md.
Authoritative inputs:
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- Test suite: c:\wine_review_dataviz\TEST_READY.md
- Explorer M4 1 handoff & proposed files:
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\handoff.md
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\proposed_bezierSpline.ts
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\proposed_NeighborSplines.tsx
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\proposed_bvhRaycast.ts
- Explorer M4 2 handoff: c:\wine_review_dataviz\.agents\teamwork\explorer_m4_2\handoff.md
- Explorer M4 3 handoff: c:\wine_review_dataviz\.agents\teamwork\explorer_m4_3\handoff.md

Your task is to implement Milestone 4 (Features 15–19):
1. Create frontend/src/lib/utils.ts (cn utility with clsx and tailwind-merge).
2. Create frontend/src/math/bezierSpline.ts (outward radial Bezier curve math & zero-allocation buffer writer).
3. Create frontend/src/math/bvhRaycast.ts (two-phase cluster culling + three-mesh-bvh PointsBVH raycaster).
4. Create frontend/src/components/canvas/NeighborSplines.tsx (single draw-call 3D spline rendering with additive blending).
5. Create frontend/src/components/overlay/ControlHUD.tsx (floating sommelier glassmorphic HUD).
6. Create frontend/src/components/overlay/FilterSliders.tsx (score range 80-100 and non-linear price range sliders).
7. Create frontend/src/components/overlay/RegionSelector.tsx (searchable region selector).
8. Create frontend/src/components/overlay/WineDetailsDrawer.tsx (wine review details, aroma tags, Top 5 Sensory Twins with Budget Dupe highlights).
9. Update frontend/src/components/canvas/InstancedWines.tsx (attach accelerated raycaster, wire isOrbitingRef guard, verify uniform filtering).
10. Update frontend/src/components/canvas/WineScene.tsx (mount NeighborSplines, pass active neighbor indices, connect OrbitControls drag guard).
11. Update frontend/src/App.tsx (interactive filter state, mount overlay components, handle wine selection).

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Verification requirements:
- Run `npm run build` in `frontend/` (`tsc -b && vite build`) — must exit code 0, 0 errors.
- Run `python -m pytest` in `c:\wine_review_dataviz` — all 147 tests must pass.
- Write your complete handoff report to c:\wine_review_dataviz\.agents\teamwork\worker_m4\handoff.md.
