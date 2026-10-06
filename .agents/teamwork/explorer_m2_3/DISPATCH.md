# Dispatch — Explorer M2-3 (Binary Serialization & End-to-End Pipeline)

**Identity**: Explorer M2-3 (`teamwork_preview_explorer`)
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\explorer_m2_3`
**Parent**: Project Orchestrator (`c9c79f42-c6c6-4389-8dbd-4889342e1823`)

## Objective
Read `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md`, `c:\wine_review_dataviz\.agents\teamwork\PROJECT.md`, and `c:\wine_review_dataviz\TEST_READY.md`.
Investigate and design Milestone 2 Features 8 & 9 and Pipeline CLI (`data_pipeline/export_bin.py` and `data_pipeline/main.py`):
1. Zero-Parse `.bin` Binary Serialization (`data_pipeline/export_bin.py`):
   - 64-byte Header layout (magic `0x454E4957`, version 1, record_count $N$, cluster_count $k$, k_neighbors 5, flags 0, section offsets).
   - Strict 4-byte alignment for all sections (`offset % 4 == 0`).
   - Contiguous columnar layout: Positions $(3N \times 4\text{B})$, Scores $(N \times 4\text{B})$, Prices $(N \times 4\text{B})$, Cluster IDs $(N \times 2\text{B})$, Region IDs $(N \times 2\text{B})$, Neighbor Indices $(5N \times 4\text{B})$.
   - Exact total byte length: $64 + 44N$ bytes.
   - Implement `serialize_binary_payload()` and `parse_binary_payload()`.
   - Validate against all 15 tests in `tests/test_binary_contract.py`.
2. Companion Metadata JSON (`public/wine_meta.json`):
   - Lookup tables for clusters (names, top aroma tags, dominant grape, average points/prices), regions, and wine titles/wineries.
3. Master Pipeline Orchestrator (`data_pipeline/main.py`):
   - CLI execution: `python -m data_pipeline.main` that runs the full pipeline from raw CSV to `frontend/public/wine_data.bin` and `frontend/public/wine_meta.json`.
4. Recommend concrete architecture, functions, and code layout in `exploration_report.md` and `handoff.md`.
Notify parent orchestrator via `send_message`.

## 2026-10-06T15:47:15Z
You are Explorer M2-3 for the wine review 3D WebGL data visualization dashboard project.
Your working directory is c:\wine_review_dataviz\.agents\teamwork\explorer_m2_3
Read ORIGINAL_REQUEST.md at c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md, PROJECT.md at c:\wine_review_dataviz\.agents\teamwork\PROJECT.md, and your dispatch brief at c:\wine_review_dataviz\.agents\teamwork\explorer_m2_3\DISPATCH.md.
Investigate and design Milestone 2 Features 8 & 9 and CLI Pipeline: Zero-Parse Binary Serialization (data_pipeline/export_bin.py), Companion Metadata JSON (wine_meta.json), and Master Pipeline CLI (data_pipeline/main.py).
Validate against tests/test_binary_contract.py.
Deliver exploration_report.md and handoff.md.
Send completion message to parent orchestrator (c9c79f42-c6c6-4389-8dbd-4889342e1823) via send_message.
