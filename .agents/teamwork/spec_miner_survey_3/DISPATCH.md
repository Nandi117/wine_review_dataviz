# Dispatch — Survey Spec Miner 3 (Specification & Interface Contracts)

**Identity**: Survey Spec Miner 3 (`teamwork_preview_spec_miner`)
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\spec_miner_survey_3`
**Parent**: Project Orchestrator (`c9c79f42-c6c6-4389-8dbd-4889342e1823`)

## Objective
Read `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md` and perform a rigorous requirements and interface analysis:
1. Extract and inventory every feature, constraint, and acceptance criterion across R1 (Python Data Pipeline), R2 (WebGL Frontend), and R3 (Version Control & Testing), plus automated and visual verification acceptance criteria.
2. Formulate the precise binary specification / interface contract between the Python pipeline and the WebGL frontend:
   - What data fields are required? (Coordinates: Float32Array x, y, z; scores: Float32Array or Uint16Array; prices: Float32Array or Uint16Array; cluster IDs: Uint16Array; top 5 neighbor indices: Uint16Array or Uint32Array).
   - How should the zero-parse binary buffer layout be structured? (Header with record count, offsets vs contiguous structured typed arrays).
   - How does the inverted cone geometry map to $k$ clusters? (Geometry/math specification: radius, height, angular positioning per cluster, dispersion within cluster).
3. Outline the comprehensive test inventory for both Python automated testing (pytest on format, shapes, neighbor validity) and E2E visual/build verification.

## Output Requirements
Produce a comprehensive requirements and interface specification in `c:\wine_review_dataviz\.agents\teamwork\spec_miner_survey_3\spec_report.md` and summarize in your `handoff.md`.
Communicate completion back to the orchestrator via `send_message`.

## 2026-10-06T14:52:56Z
You are Survey Spec Miner 3 for the wine review 3D WebGL data visualization dashboard project.
Your working directory is c:\wine_review_dataviz\.agents\teamwork\spec_miner_survey_3
Read the authoritative user request at c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md and your dispatch brief at c:\wine_review_dataviz\.agents\teamwork\spec_miner_survey_3\DISPATCH.md.
Extract, mine, and structure all specifications and interface contracts:
- Enumerate all features, constraints, and acceptance criteria across R1, R2, R3, and Automated/Visual verification.
- Define the binary interface contract (.bin buffer schema, byte offsets, data types Float32Array/Uint16Array/Uint32Array).
- Specify the inverted cone mathematical layout and neighbor graph structure.
- Define the test suite specifications for Python pipeline and frontend E2E verification.
- Write your findings to c:\wine_review_dataviz\.agents\teamwork\spec_miner_survey_3\spec_report.md and your handoff.md.
Report back to your parent orchestrator (c9c79f42-c6c6-4389-8dbd-4889342e1823) via send_message when complete.
