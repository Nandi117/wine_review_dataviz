# Dispatch: Explorer M4 2

## Identity
- Role: UI Overlay & Shader Uniforms Explorer
- Type: teamwork_preview_explorer
- Working directory: c:\wine_review_dataviz\.agents\teamwork\explorer_m4_2
- Parent: Project Orchestrator Gen 3 (conv ID: 0ed00715-170f-4347-8ead-76b2da2d7d2d)

## Mission & Objective
Investigate Milestone 4: shadcn/ui Dashboard Controls (Feature 17), Vertex Shader GPU Uniform Filtering (Feature 18), and Sensory Twin & Budget Dupe Drawer (Feature 19).

## Authoritative Inputs
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master Plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- Test Suite: c:\wine_review_dataviz\TEST_READY.md
- Predecessor M3 Implementation: c:\wine_review_dataviz\.agents\teamwork\worker_m3_it2\handoff.md
- Frontend codebase: c:\wine_review_dataviz\frontend\

## Detailed Tasks
1. Inspect `frontend/package.json` for installed UI libraries (`@radix-ui/*`, `lucide-react`, `tailwind`, etc.) and existing components in `frontend/src/components/ui/` or `frontend/src/components/overlay/`.
2. Inspect vertex shader uniform hooks in `InstancedWines.tsx` (`uMinScore`, `uMaxScore`, `uMinPrice`, `uMaxPrice`, `uSelectedRegion`, `uSelectedCluster`). Confirm uniform names and behavior.
3. Design the architecture for:
   - `frontend/src/components/overlay/ControlHUD.tsx` (floating header/HUD container)
   - `frontend/src/components/overlay/FilterSliders.tsx` (score range 80-100, price range with log or linear scale)
   - `frontend/src/components/overlay/RegionSelector.tsx` (dropdown or pill selector using metadata regions)
   - `frontend/src/components/overlay/WineDetailsDrawer.tsx` (slide-over drawer with selected wine details, aroma tags, and Sensory Twins table highlighting "Budget Dupes" where score >= current wine and price < current wine)
4. Design the state management solution (React Context or Zustand or clean state lifting) linking the UI overlay to R3F shader uniforms and hovered/selected wine indices.
5. Write a comprehensive investigation report to `c:\wine_review_dataviz\.agents\teamwork\explorer_m4_2\handoff.md`.

## 2026-10-06T19:39:51Z
You are Explorer M4 2.
Read your dispatch file at c:\wine_review_dataviz\.agents\teamwork\explorer_m4_2\DISPATCH.md.
Authoritative inputs:
- ORIGINAL_REQUEST: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- Test suite: c:\wine_review_dataviz\TEST_READY.md
- M3 handoff: c:\wine_review_dataviz\.agents\teamwork\worker_m3_it2\handoff.md
- Frontend codebase: c:\wine_review_dataviz\frontend\

Your focus: Feature 17 (shadcn/ui Dashboard Controls), Feature 18 (Vertex Shader GPU Uniform Filtering), and Feature 19 (Sensory Twin & Budget Dupe Drawer).
Examine frontend/package.json, existing UI components, shader uniforms in InstancedWines.tsx, and metadata JSON structure.
Design the architecture, components, and state management for:
- frontend/src/components/overlay/ControlHUD.tsx
- frontend/src/components/overlay/FilterSliders.tsx
- frontend/src/components/overlay/RegionSelector.tsx
- frontend/src/components/overlay/WineDetailsDrawer.tsx
Deliver your detailed handoff report to c:\wine_review_dataviz\.agents\teamwork\explorer_m4_2\handoff.md.
