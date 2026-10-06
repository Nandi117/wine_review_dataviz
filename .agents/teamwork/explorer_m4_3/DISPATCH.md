# Dispatch: Explorer M4 3

## Identity
- Role: R3F Canvas Integration & Performance Explorer
- Type: teamwork_preview_explorer
- Working directory: c:\wine_review_dataviz\.agents\teamwork\explorer_m4_3
- Parent: Project Orchestrator Gen 3 (conv ID: 0ed00715-170f-4347-8ead-76b2da2d7d2d)

## Mission & Objective
Investigate Milestone 4: End-to-end R3F Scene composition, Canvas event dispatching, camera controls coordination (OrbitControls vs hover interactions), and build/runtime performance.

## Authoritative Inputs
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master Plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- Test Suite: c:\wine_review_dataviz\TEST_READY.md
- Predecessor M3 Implementation: c:\wine_review_dataviz\.agents\teamwork\worker_m3_it2\handoff.md
- Frontend codebase: c:\wine_review_dataviz\frontend\

## Detailed Tasks
1. Inspect `frontend/src/App.tsx`, `frontend/src/components/canvas/WineScene.tsx`, and `frontend/src/components/canvas/InstancedWines.tsx`.
2. Analyze how hover events, click events, and camera OrbitControls coexist without interference or performance lag.
3. Determine how `NeighborSplines.tsx` should be mounted in the R3F scene graph (inside `WineScene.tsx` or alongside `InstancedWines.tsx`).
4. Analyze metadata loading (`wine_meta.json`) in relation to binary loading (`wine_data.bin`) and how wine details (title, variety, winery, aroma keywords, price, points) are accessed on hover/select.
5. Identify any potential TypeScript compilation issues, missing packages, or CSS/styling integration hurdles.
6. Provide a concrete, step-by-step implementation roadmap for Worker M4 with exact file paths and interfaces.
7. Write a comprehensive investigation report to `c:\wine_review_dataviz\.agents\teamwork\explorer_m4_3\handoff.md`.


## 2026-10-06T19:39:51Z
You are Explorer M4 3.
Read your dispatch file at c:\wine_review_dataviz\.agents\teamwork\explorer_m4_3\DISPATCH.md.
Authoritative inputs:
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- Test suite: c:\wine_review_dataviz\TEST_READY.md
- M3 handoff: c:\wine_review_dataviz\.agents\teamwork\worker_m3_it2\handoff.md
- Frontend codebase: c:\wine_review_dataviz\frontend\

Your focus: System Integration, R3F Scene composition, and performance architecture.
Examine frontend/src/App.tsx, WineScene.tsx, InstancedWines.tsx, package.json, and styles.
Analyze how hover events, click events, orbit controls, splines, and UI overlays integrate smoothly with zero frame drops.
Map out the full file-by-file roadmap and interface contracts for Worker M4.
Deliver your detailed handoff report to c:\wine_review_dataviz\.agents\teamwork\explorer_m4_3\handoff.md.
