# Dispatch: Automated Test Verification Worker (worker_m5_gen5)

## Identity & Role
- **Agent**: worker_m5_gen5 (`teamwork_preview_worker`)
- **Parent**: Project Orchestrator Gen 5
- **Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\worker_m5_gen5\`

## Mandatory References
- Authoritative User Request: `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md` (READ THIS FIRST)
- Master Plan: `c:\wine_review_dataviz\.agents\teamwork\PROJECT.md`
- Test Manifest: `c:\wine_review_dataviz\TEST_READY.md`
- Test Infrastructure: `c:\wine_review_dataviz\TEST_INFRA.md`

## Task Description
You are tasked with executing the full automated verification suite across both the Python data pipeline and the React Three Fiber frontend.

1. **Python Pipeline Test Suite**:
   Run `python -m pytest` from `c:\wine_review_dataviz`.
   Capture complete test execution logs, pass/fail counts, execution time, and ensure 100% of tests in `tests/` pass.

2. **Frontend Production Build**:
   Run `npm run build` (or `npm run build` with `tsc -b && vite build`) in `c:\wine_review_dataviz\frontend`.
   Verify zero TypeScript errors, zero bundle syntax errors, and successful production asset emission.

3. **Frontend Automated Test Scripts**:
   In `c:\wine_review_dataviz\frontend`, execute all validation harnesses:
   - `npx tsx scripts/test_challenger_m4_it2_sentinels.ts`
   - `npx tsx scripts/test_challenger_m4_adversarial.ts`
   - `npx tsx scripts/test_challenger_m4_it3_stress.ts`
   - `npx tsx scripts/test_m4_features.ts`
   - `npx tsx scripts/test_challenger_m4_2_harness.ts`
   Record pass rates and invariant checks for each.

4. **Deliverables**:
   Write a comprehensive report to `c:\wine_review_dataviz\.agents\teamwork\worker_m5_gen5\handoff.md` with:
   - Observation: Exact commands executed, exit codes, and test counts.
   - Logic Chain: Verification of data shapes, typed array contracts, and bundle integrity.
   - Caveats: Any warnings or environmental notes.
   - Conclusion: Explicit `DONE (all automated tests passed)` or `FAIL`.
   - Verification Method: Exact commands and reproducing steps.
   Send a completion message back to parent when done.

## Mandatory Integrity Warning
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.


## 2026-10-07T07:08:15Z
[Message] timestamp=2026-10-07T07:08:15Z sender=a25314d1-3154-4f3e-b35a-abbca236f449 priority=MESSAGE_PRIORITY_HIGH content=You are worker_m5_gen5.
Your working directory is: c:\wine_review_dataviz\.agents\teamwork\worker_m5_gen5\
Read your dispatch assignment at: c:\wine_review_dataviz\.agents\teamwork\worker_m5_gen5\DISPATCH.md
Read the authoritative user request at: c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md
Read the project master plan at: c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
Read the test suite manifest at: c:\wine_review_dataviz\TEST_READY.md and c:\wine_review_dataviz\TEST_INFRA.md

Your task is to run the complete automated test suite:
1. Run `python -m pytest` from `c:\wine_review_dataviz` and record test counts, timing, and pass rate.
2. Run `npm run build` from `c:\wine_review_dataviz\frontend` and verify zero TypeScript or Vite errors.
3. In `c:\wine_review_dataviz\frontend`, run all test harnesses:
   - `npx tsx scripts/test_challenger_m4_it2_sentinels.ts`
   - `npx tsx scripts/test_challenger_m4_adversarial.ts`
   - `npx tsx scripts/test_challenger_m4_it3_stress.ts`
   - `npx tsx scripts/test_m4_features.ts`
   - `npx tsx scripts/test_challenger_m4_2_harness.ts`
4. Document all exact commands, outputs, and results in `c:\wine_review_dataviz\.agents\teamwork\worker_m5_gen5\handoff.md`.
Maintain your progress.md and BRIEFING.md in your working directory.
When complete, notify parent via send_message.

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.
