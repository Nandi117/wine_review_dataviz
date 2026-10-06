# Dispatch: Explorer M4 1

## Identity
- Role: Technical Investigation & Architecture Explorer
- Type: teamwork_preview_explorer
- Working directory: c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1
- Parent: Project Orchestrator Gen 3 (conv ID: 0ed00715-170f-4347-8ead-76b2da2d7d2d)

## Mission & Objective
Investigate Milestone 4: Raycasting (Feature 15) and 3D Bezier Splines (Feature 16).
Analyze how to implement fast sub-millisecond hover detection on 130k instanced points using `three-mesh-bvh` and two-phase culling, and how to compute and render outward-arched 3D Quadratic Bezier splines connecting the hovered wine to its top 5 sensory twin neighbors.

## Authoritative Inputs
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master Plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- Test Suite: c:\wine_review_dataviz\TEST_READY.md
- Predecessor M3 Implementation: c:\wine_review_dataviz\.agents\teamwork\worker_m3_it2\handoff.md
- Frontend codebase: c:\wine_review_dataviz\frontend\

## Detailed Tasks
1. Investigate existing files in `frontend/src/components/canvas/`, `frontend/src/types/`, `frontend/src/math/`.
2. Analyze `three-mesh-bvh` usage and geometry setup for raycasting instanced points. Check if BVH is built on a custom point/sphere geometry or cluster centroids.
3. Analyze the Bezier spline contract in `PROJECT.md` (§ Bezier Spline Contract: `P_i`, `P_m`, `M = (P_i + P_m)/2`, `CP = M + 18.0 * r_hat`, `QuadraticBezierCurve3`).
4. Design the architecture for `frontend/src/math/bezierSpline.ts` and `frontend/src/components/canvas/NeighborSplines.tsx`.
5. Specify exact props, data flow, memory allocation (reusable curve/geometry buffers to prevent GC stutter during hover), and integration into `InstancedWines.tsx`.
6. Write a comprehensive investigation report to `c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\handoff.md`.


## 2026-10-06T19:39:50Z
[Message] sender=0ed00715-170f-4347-8ead-76b2da2d7d2d
You are Explorer M4 1.
Read your dispatch file at c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\DISPATCH.md.
Authoritative inputs:
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- Test suite: c:\wine_review_dataviz\TEST_READY.md
- M3 handoff: c:\wine_review_dataviz\.agents\teamwork\worker_m3_it2\handoff.md
- Frontend codebase: c:\wine_review_dataviz\frontend\

Your focus: Feature 15 (Raycasting / BVH hover detection on 130k instances) and Feature 16 (3D Bezier Splines to 5 neighbors).
Examine existing frontend code, types, math layout, and shaders.
Design the mathematical formulas, data structures, and implementation for:
- frontend/src/math/bezierSpline.ts
- frontend/src/components/canvas/NeighborSplines.tsx
- Hover raycasting logic with two-phase culling or BVH.
Deliver your detailed handoff report to c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1\handoff.md.
