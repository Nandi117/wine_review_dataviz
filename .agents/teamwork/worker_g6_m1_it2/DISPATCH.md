## 2026-10-14T12:22:19Z
You are worker_g6_m1_it2.
Your working directory is: c:\wine_review_dataviz\.agents\teamwork\worker_g6_m1_it2\
Your project root is: c:\wine_review_dataviz

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

MANDATORY FIRST STEP:
Read c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md (specifically ## 2026-10-14T10:58:10Z).
Also read:
- c:\wine_review_dataviz\docs\FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md
- c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_it2_3\handoff.md (Unified Worker Specification & prioritized fixes)
- c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_it2_1\handoff.md (Distillation & cache bug analysis)
- c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_it2_2\handoff.md (Viability scaling & pilot NMI analysis)

Exclusive Write Ownership:
- data_pipeline/schemas.py
- data_pipeline/distill.py
- data_pipeline/embedding.py
- data_pipeline/clustering.py
- tests/test_challenger_g6_m1_distill.py
- tests/test_challenger_g6_m1_empirical.py
- tests/data/pilot_500.bin
- tests/data/pilot_500_meta.json

Your Implementation Tasks:
1. Priority 1 (Schemas & Distillation):
   - In `data_pipeline/schemas.py`: update `clean_quote` and `clean_aroma` to return `""` when `v is None` (prevents stringification of `None` to `"None"` which leaked into reviews containing "none").
   - In `data_pipeline/distill.py`: in `verify_extraction`, check `if isinstance(extraction, WineSensoryExtraction): model = extraction` before checking `dict`, and default to `WineSensoryExtraction()` if `extraction` is None or invalid type.
   - In `data_pipeline/distill.py`: in `DistillationCache._load_cache`, open with `encoding="utf-8", errors="replace"` so corrupted binary bytes do not crash with `UnicodeDecodeError`.
2. Priority 2 (Embedding):
   - In `data_pipeline/embedding.py`: ensure full Gen 6 implementation (canonical prompt builder, BGE 384D float32, L2 norm) is in place, and update `build_canonical_sensory_string` to use `p_dict.get("aromas") or []` and `p_dict.get(...) or "not_mentioned"` to safely handle null keys. (Refer to `explorer_g6_m1_it2_3/proposed_embedding.py`).
3. Priority 3 (Clustering Viability):
   - In `data_pipeline/clustering.py`: update `validate_cluster_viability` to use pro-rata scaling: `effective_min_size = max(3, int(min_size * (N / RECORD_COUNT)))` when `N < RECORD_COUNT`, cleanly supporting pilot $N=500$ (where effective_min_size=3 or 5, so cluster 0 with count 7 passes).
4. Priority 4 (Tests & Pilot Rerun):
   - In `tests/test_challenger_g6_m1_distill.py`: remove the 4 `@pytest.mark.xfail` decorators and verify all 23 tests PASS.
   - Run `python -m pytest tests/` to confirm that all test suites pass (target ~486/486 passed, 0 failures, 0 xfails).
   - Rerun the Stage 1 Pilot validation: `python -m data_pipeline.main --sample-size 500 --use-llm-distill --ollama-model llama3:8b --output-bin tests/data/pilot_500.bin --output-meta tests/data/pilot_500_meta.json` (will complete in ~15-20 seconds using the 500 pre-cached entries in `distill_cache.jsonl`).
   - Validate that `tests/data/pilot_500.bin` is exactly 22,064 bytes, 4-byte aligned, 0 self-loops, and `tests/data/pilot_500_meta.json` has valid cluster profiles and sommelier titles.

Write your handoff report to `c:\wine_review_dataviz\.agents\teamwork\worker_g6_m1_it2\handoff.md`, update your `progress.md`, and notify orchestrator Gen 6 (Conv ID: 2dc54481-0ef1-453a-b06b-5dfc0155a5b8).
