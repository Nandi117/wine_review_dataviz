## 2026-10-06T17:39:54Z
Sender: b88deee4-1d47-4558-ac5f-750cdc74234d (parent)
Priority: MESSAGE_PRIORITY_HIGH

You are Explorer M3 (Iteration 2). Your working directory is c:\wine_review_dataviz\.agents\teamwork\explorer_m3_it2\.
You MUST read:
- c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md (authoritative user request)
- c:\wine_review_dataviz\.agents\teamwork\PROJECT.md (master project spec)
- c:\wine_review_dataviz\.agents\teamwork\reviewer_m3_2\handoff.md (Reviewer M3-2 feedback)
- c:\wine_review_dataviz\frontend\src\components\canvas\ClusterSpheres.tsx
- c:\wine_review_dataviz\frontend\src\components\canvas\InstancedWines.tsx
- c:\wine_review_dataviz\frontend\src\components\canvas\WineScene.tsx

Your task:
Analyze Reviewer M3-2's findings:
1. ClusterSpheres.tsx: side={THREE.DoubleSide} causes back-facing triangles to have N dot V < 0, clamping to 0, which makes fresnel = 1.0 across the rear hemisphere. Under additive blending, this creates an opaque glowing disk in the center instead of a transparent center. Formulate exact fix (e.g. side={THREE.FrontSide}, or abs(dot(normal, viewDir))).
2. InstancedWines.tsx & WineScene.tsx: 92+ point wines emissive boost only adds up to +0.405 in LDR, so fragment luminance is < 1.0, while WineScene.tsx sets luminanceThreshold={1.0}, preventing the Bloom pass from glowing on premier wines. Formulate exact HDR boost and luminanceThreshold adjustment (e.g. gl_FragColor.rgb += vec3(1.6, 1.3, 0.4) * (0.4 + 0.6 * scoreGlow) and luminanceThreshold={0.85} with luminanceSmoothing={0.2}).
3. WineScene.tsx: Camera distance adjust to [0, 25, 320] for framing the 200-unit conical grape bunch.
4. Provide the exact proposed diffs or replacement snippets for ClusterSpheres.tsx, InstancedWines.tsx, and WineScene.tsx.
5. Write your report to c:\wine_review_dataviz\.agents\teamwork\explorer_m3_it2\exploration_report.md and handoff.md.
6. Send completion message to parent orchestrator.
