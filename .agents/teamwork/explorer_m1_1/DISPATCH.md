# Dispatch — Explorer M1-1 (Ingestion & Data Sanitization)

**Identity**: Explorer M1-1 (`teamwork_preview_explorer`)
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_1`
**Parent**: Project Orchestrator (`c9c79f42-c6c6-4389-8dbd-4889342e1823`)

## Objective
Read `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md` and `c:\wine_review_dataviz\.agents\teamwork\PROJECT.md`.
Focus on Milestone 1 — Feature 1: Data Ingestion & Sanitization (`data_pipeline/ingest.py`):
1. Investigate the schema and data quality of `data/raw/winemag-data-130k-v2.csv`.
2. Design the exact implementation strategy for data ingestion:
   - Reading columns: `title`, `country`, `province`, `region_1`, `variety`, `winery`, `points`, `price`, `description`.
   - Handling missing prices (8,996 rows): Strategy to impute using median price grouped by variety and country, with global median fallback, preserving all 129,971 records.
   - Text normalization for descriptions (stripping accents/special characters, whitespace cleanup).
   - Exporting cleaned records/DataFrame with strict types (`float32` for points/prices, string IDs).
3. Specify unit test requirements and error handling.
4. Recommend concrete architecture and code structure in `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_1\exploration_report.md` and `handoff.md`.
Communicate completion back to orchestrator via `send_message`.

## 2026-10-06T15:08:24Z
You are Explorer M1-1 for the wine review 3D WebGL data visualization dashboard project.
Your working directory is c:\wine_review_dataviz\.agents\teamwork\explorer_m1_1
Read ORIGINAL_REQUEST.md at c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md, PROJECT.md at c:\wine_review_dataviz\.agents\teamwork\PROJECT.md, and your dispatch brief at c:\wine_review_dataviz\.agents\teamwork\explorer_m1_1\DISPATCH.md.
Investigate and design Milestone 1 Feature 1: Data Ingestion & Sanitization (data_pipeline/ingest.py).
- Inspect CSV data, null prices handling (impute via variety/country median to keep all 129,971 records), text cleanup, and export types.
- Deliver your report in exploration_report.md and handoff.md.
Send a completion message to parent orchestrator (c9c79f42-c6c6-4389-8dbd-4889342e1823) via send_message when complete.
