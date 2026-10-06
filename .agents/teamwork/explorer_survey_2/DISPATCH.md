# Dispatch — Survey Explorer 2 (Frontend & WebGL / R3F)

**Identity**: Survey Explorer 2 (`teamwork_preview_explorer`)
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\explorer_survey_2`
**Parent**: Project Orchestrator (`c9c79f42-c6c6-4389-8dbd-4889342e1823`)

## Objective
Read `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md` and survey the repository and frontend toolchain for WebGL / R3F requirements (R2, R3):
1. Check existing frontend files, Node.js version, package managers (npm/pnpm/yarn), existing `package.json` if any, Vite, React, TypeScript setup.
2. Investigate the WebGL frontend requirements: React Three Fiber, Web Worker loading of the custom `.bin` file, single `InstancedMesh` for 130k nodes arranged in an inverted cone shape, `shadcn/ui` components for sliders and region selectors, and `three-mesh-bvh` for CPU hover raycasting with 3D Bezier splines drawn to the 5 neighbor nodes.
3. Investigate performance constraints (130k instances in Three.js, instanced buffer attributes, shader vs matrix transforms, BVH raycasting efficiency, worker binary deserialization).
4. Identify dependencies, package installation needs, Vite configuration, and testing/build verification (`npm run build`, dev server launch).

## Output Requirements
Produce a comprehensive report in `c:\wine_review_dataviz\.agents\teamwork\explorer_survey_2\survey_report.md` and summarize in your `handoff.md`.
Communicate completion back to the orchestrator via `send_message`.

## 2026-10-06T14:52:55Z
You are Survey Explorer 2 for the wine review 3D WebGL data visualization dashboard project.
Your working directory is c:\wine_review_dataviz\.agents\teamwork\explorer_survey_2
Read the authoritative user request at c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md and your dispatch brief at c:\wine_review_dataviz\.agents\teamwork\explorer_survey_2\DISPATCH.md.
Survey the frontend and WebGL / R3F toolchain and requirements (R2, R3):
- Check frontend environment: Node.js, npm/pnpm, package.json, TypeScript, Vite.
- Analyze WebGL requirements: React Three Fiber, Web Worker binary loader, single InstancedMesh for 130k nodes in an inverted cone shape, shadcn/ui controls (sliders, region selectors), three-mesh-bvh for hover raycasting, 3D Bezier splines to 5 neighbor nodes.
- Evaluate build and performance considerations.
- Write your findings to c:\wine_review_dataviz\.agents\teamwork\explorer_survey_2\survey_report.md and your handoff.md.
Report back to your parent orchestrator (c9c79f42-c6c6-4389-8dbd-4889342e1823) via send_message when complete.
