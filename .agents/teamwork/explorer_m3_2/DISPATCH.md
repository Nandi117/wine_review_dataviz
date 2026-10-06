# Dispatch: Explorer M3-2
Task: Exploration of InstancedMesh, Conical Spiral Geometry & Performance Layout for Milestone 3.
Working directory: c:\wine_review_dataviz\.agents\teamwork\explorer_m3_2
Reference request: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
Master project spec: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md

## 2026-10-06T17:03:04Z
From: b88deee4-1d47-4558-ac5f-750cdc74234d
Priority: MESSAGE_PRIORITY_HIGH

You are Explorer M3-2. Your working directory is c:\wine_review_dataviz\.agents\teamwork\explorer_m3_2\.
You MUST read:
- c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- c:\wine_review_dataviz\.agents\teamwork\PROJECT.md

Your task:
Investigate and design:
1. Mathematical layout module: frontend/src/math/conicalLayout.ts:
   - Exact implementation of Generalized Fibonacci Conical Spiral: H = 200.0, R_top = 85.0, R_bottom = 12.0, gamma = 0.85, theta = 137.5077 deg.
   - Cluster centers C_c in 3D space for each cluster c in [0, k-1].
   - World position computation: P_i = C_cluster(i) + 24.0 * U_i.
2. Single InstancedMesh component: frontend/src/components/canvas/InstancedWines.tsx:
   - Renders all 129,971 instances in 1 single draw call at 60 FPS.
   - Geometry: low-poly sphere or icosahedron (e.g. IcosahedronGeometry(0.35, 1)).
   - InstancedBufferAttribute: instanceMatrix (4x4 transform with world position P_i), instanceColor (color coded by cluster or rating/variety, e.g. sommelier palette).
   - Custom shader or Material adjustments: support for scale uniform filtering (scaling filtered-out instances to 0 in vertex shader for 0ms latency).
3. Benchmark and performance considerations for 130k instances on modern GPUs.
4. Provide concrete, drop-in code implementations for conicalLayout.ts and InstancedWines.tsx.
5. Write your findings in c:\wine_review_dataviz\.agents\teamwork\explorer_m3_2\exploration_report.md.
6. Send completion message to parent orchestrator.
