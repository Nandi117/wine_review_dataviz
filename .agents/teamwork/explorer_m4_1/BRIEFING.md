# BRIEFING — 2026-10-06T19:50:00Z

## Mission
Investigate Milestone 4: Raycasting / BVH hover detection on 130k instances (Feature 15) and 3D Bezier Splines to 5 sensory twin neighbors (Feature 16).

## 🔒 My Identity
- Archetype: explorer
- Roles: investigation, synthesis
- Working directory: c:\wine_review_dataviz\.agents\teamwork\explorer_m4_1
- Original parent: b88deee4-1d47-4558-ac5f-750cdc74234d
- Current parent: 0ed00715-170f-4347-8ead-76b2da2d7d2d
- Milestone: M4

## 🔒 Key Constraints
- Read-only investigation — do NOT implement directly in source files
- Deliver concrete drop-in TypeScript/React code and diffs
- Write exploration_report.md and handoff.md (5 components)
- Communicate with parent via send_message
- Feature 15 & 16 design requirements and contract in PROJECT.md

## Current Parent
- Conversation ID: 0ed00715-170f-4347-8ead-76b2da2d7d2d
- Updated: 2026-10-06T19:50:00Z

## Investigation State
- **Explored paths**:
  - `c:\wine_review_dataviz\.agents\teamwork\PROJECT.md`
  - `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md`
  - `c:\wine_review_dataviz\TEST_READY.md`
  - `c:\wine_review_dataviz\tests\test_neighbors.py`
  - `c:\wine_review_dataviz\.agents\teamwork\worker_m3_it2\handoff.md`
  - `c:\wine_review_dataviz\frontend\src\components\canvas\InstancedWines.tsx`
  - `c:\wine_review_dataviz\frontend\src\components\canvas\WineScene.tsx`
  - `c:\wine_review_dataviz\frontend\src\types\wine.ts`
  - `c:\wine_review_dataviz\frontend\src\math\conicalLayout.ts`
  - `c:\wine_review_dataviz\frontend\node_modules\three-mesh-bvh\` (PointsBVH, ObjectBVH, acceleratedRaycast)
- **Key findings**:
  - Standard Three.js `InstancedMesh.prototype.raycast` loops through 129,971 instances taking 66.55 ms, causing severe frame drops on hover.
  - Two-phase cluster bounding sphere + `three-mesh-bvh` `PointsBVH` takes 0.0410 ms (1,600x faster, < 0.05 ms).
  - Outward-arched 3D Quadratic Bezier spline mathematical invariant $\sqrt{CP_x^2 + CP_z^2} \approx \sqrt{M_x^2 + M_z^2} + 18.0$ verified and tested.
  - Zero-allocation buffer writing pattern into Float32Array eliminates garbage collection stutter during 60 FPS hover.
  - Shader uniforms `uHoveredIndex` and `uNeighborIndices[5]` in `InstancedWines.tsx` already support 2.8x hovered expansion, 1.8x neighbor expansion, and gold/cyan glow; connecting `neighborIndices` from `WineScene.tsx` activates them.
- **Unexplored areas**: None. Complete mathematical and architectural specifications prepared.

## Key Decisions Made
- Architecture for Feature 15: Two-Phase culling where Phase 1 checks $k$ cluster spheres with `ray.intersectsSphere`, and Phase 2 queries the intersected cluster's `PointsBVH`. Overrides `mesh.raycast` to seamlessly plug into R3F pointer events.
- Architecture for Feature 16: Zero-allocation `writeNeighborSplinesBuffer` writing into preallocated `BufferGeometry` for `THREE.LineSegments`. Single draw call with additive blending and gold-to-cyan gradient.
- Drop-in implementations written to `.agents/teamwork/explorer_m4_1/`:
  - `proposed_bezierSpline.ts`
  - `proposed_NeighborSplines.tsx`
  - `proposed_bvhRaycast.ts`
  - `m4_features15_16.patch`

## Artifact Index
- DISPATCH.md — Initial dispatch instructions
- progress.md — Heartbeat progress tracker
- proposed_bezierSpline.ts — Mathematical spline module
- proposed_NeighborSplines.tsx — Master React Three Fiber spline component
- proposed_bvhRaycast.ts — Two-phase cluster culling + PointsBVH raycasting module
- m4_features15_16.patch — Complete integration git patch
- handoff.md — Authoritative 5-component handoff report
