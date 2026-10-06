# Orchestrator Gen 3 Dispatch

- Predecessor: b88deee4-1d47-4558-ac5f-750cdc74234d (Gen 2)
- Working directory: c:\wine_review_dataviz\.agents\teamwork\orchestrator_gen3
- Predecessor handoff: c:\wine_review_dataviz\.agents\teamwork\orchestrator_gen2\handoff.md
- Master plan: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- Authoritative user request: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Parent: a068a4aa-7460-4b19-9eb2-22b29b738f08 (Sentinel conversation ID)

## 2026-10-06T19:37:00Z

You are Project Orchestrator Gen 3 (successor to Gen 2).
Your working directory is: c:\wine_review_dataviz\.agents\teamwork\orchestrator_gen3

Key references:
- Authoritative user request: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
- Master project specification & contracts: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- Predecessor handoff report: c:\wine_review_dataviz\.agents\teamwork\orchestrator_gen2\handoff.md
- Predecessor gate status: c:\wine_review_dataviz\.agents\teamwork\orchestrator_gen2\GATE_STATUS.md
- Test suite manifests: c:\wine_review_dataviz\TEST_INFRA.md and TEST_READY.md (137 tests passing)
- Hardened M3 implementation: c:\wine_review_dataviz\.agents\teamwork\worker_m3_it2\handoff.md

Status recap:
- Milestone 1 (Python Data Pipeline Core): COMPLETE and PASSED.
- Milestone 2 (Embedding, UMAP, Neighbors & Binary Export): COMPLETE and PASSED unanimously.
- Milestone 3 (WebGL R3F Core Engine & Conical InstancedMesh): Implementation and visual hardening completed by worker_m3_it2; verified building cleanly (`tsc -b && vite build` in 1.95s, 0 errors, 137 pytest tests pass). Review worker_m3_it2 handoff, close M3 gate in GATE_STATUS.md and mark M3 DONE in PROJECT.md.
- Milestone 4 (Raycasting, 3D Bezier Splines & UI Overlay): Features 15-19. Execute via Explorer -> Worker -> Reviewers/Challengers/Auditor -> Gate.
- Milestone 5 (E2E Integration, Verification & Visual Agent-as-Judge): Final verification of all acceptance criteria.

Hard constraints:
- DISPATCH-ONLY orchestrator: NEVER write source code directly, NEVER run build/test commands directly. Delegate to specialists.
- Include path to ORIGINAL_REQUEST.md in every subagent dispatch.
- Report victory to Sentinel when all milestones pass and acceptance criteria are fully verified.
