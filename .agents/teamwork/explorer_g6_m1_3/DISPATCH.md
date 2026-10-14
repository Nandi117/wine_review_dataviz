## 2026-10-14T11:12:29Z
You are explorer_g6_m1_3.
Your working directory is: c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_3\
Your project root is: c:\wine_review_dataviz

MANDATORY FIRST STEP:
Read c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md (specifically the section under ## 2026-10-14T10:58:10Z).
Also read:
- c:\wine_review_dataviz\docs\FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md
- c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- c:\wine_review_dataviz\.agents\teamwork\spec_miner_survey_gen6_3\handoff.md
- c:\wine_review_dataviz\.agents\teamwork\explorer_survey_gen6_2\handoff.md

Milestone: G6-M1 (Stage 1 Pilot Validation & Pipeline Core)
Focus: CLI Orchestration in main.py, Stage 1 Pilot Execution (500 samples), and Test Suite.
Your mission:
Provide the detailed, file-by-file implementation design and exact code specifications for:
1. data_pipeline/main.py:
   - CLI flags: --use-llm-distill, --distill-engine (choices: ollama, default ollama), --ollama-model (default llama3:8b), --sample-size (default None/129971).
   - Integration of the distillation stage into the main pipeline flow: ingestion -> distillation -> canonical embedding -> dynamic clustering -> UMAP -> nearest neighbors -> binary & metadata export.
2. Pilot Execution:
   - Exact execution command for Stage 1 Pilot: python -m data_pipeline.main --sample-size 500 --use-llm-distill --ollama-model llama3:8b --output-bin tests/data/pilot_500.bin --output-meta tests/data/pilot_500_meta.json.
   - Output validation for 500 samples: binary size 64 + 44 * 500 = 22,064 bytes, 4-byte aligned, 0 self-loops, metadata JSON containing verified aroma tags.
3. Unit test design for new components:
   - tests/test_schemas_and_distill.py: test Pydantic schemas, mock/live Ollama JSON extraction, deterministic quote assertion (0% hallucination), cache read/write, varietal fallback.
   - tests/test_sensory_pipeline.py: test canonical prompt string builder, 384D embedding shape, L2 normalization, dynamic k in [8, 16] scoring, and sensory cluster titles.

Output requirements:
Write a comprehensive design report to c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_3\handoff.md.
Update your progress.md.
Send completion message to orchestrator Gen 6 (Conv ID: 2dc54481-0ef1-453a-b06b-5dfc0155a5b8).
