## 2026-10-14T11:12:28Z
You are explorer_g6_m1_1.
Your working directory is: c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_1\
Your project root is: c:\wine_review_dataviz

MANDATORY FIRST STEP:
Read c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md (specifically the section under ## 2026-10-14T10:58:10Z).
Also read:
- c:\wine_review_dataviz\docs\FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md
- c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- c:\wine_review_dataviz\.agents\teamwork\spec_miner_survey_gen6_3\handoff.md
- c:\wine_review_dataviz\.agents\teamwork\explorer_survey_gen6_1\handoff.md

Milestone: G6-M1 (Stage 1 Pilot Validation & Pipeline Core)
Focus: R1 Grounded LLM Sensory Distillation.
Your mission:
Provide the detailed, file-by-file implementation design and exact code specifications for:
1. data_pipeline/schemas.py: Exact Pydantic models ExtractedAroma and WineSensoryExtraction with strict Literal enums for acidity, tannins, body, and oak.
2. data_pipeline/distill.py:
   - Function extract_sensory_profile_ollama(text, model="llama3:8b", endpoint="http://127.0.0.1:11434") with format="json", temperature=0.0.
   - System prompt verbatim from spec.
   - verify_extraction(raw_review: str, extraction: WineSensoryExtraction) -> dict: strictly enforce quote.lower() in raw_review.lower().
   - Resumable cache implementation: DistillationCache using JSONL (or SQLite) at data_pipeline/cache/distill_cache.jsonl keyed by SHA-256 hash of review text.
   - Varietal baseline fallback function for empty aromas or non-evaluative text.
   - Batch execution function batch_distill_reviews(...) supporting ThreadPoolExecutor (concurrency=4) for parallel Ollama calls.
3. Pip requirements installation strategy: exact command pip install pydantic sentence-transformers.

Output requirements:
Write a comprehensive design report to c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_1\handoff.md.
Update your progress.md.
Send completion message to orchestrator Gen 6 (Conv ID: 2dc54481-0ef1-453a-b06b-5dfc0155a5b8).
