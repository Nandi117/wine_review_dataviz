# Dispatch Brief — Worker M2 (Milestone 2: Pipeline Enrichment & Serialization)

**Agent**: Worker M2 (`teamwork_preview_worker`)  
**Parent Orchestrator**: `c9c79f42-c6c6-4389-8dbd-4889342e1823`  
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\worker_m2\`  
**Date**: 2026-10-06  

---

## Mission & Scope
Implement Milestone 2: Embeddings, Intra-Cluster 3D UMAP, Top-5 Sensory Twins, Zero-Parse Binary Serialization, and Master CLI Pipeline.

### Exclusively Owned Files:
- `data_pipeline/embedding.py`
- `data_pipeline/umap_model.py`
- `data_pipeline/neighbors.py`
- `data_pipeline/export_bin.py`
- `data_pipeline/main.py`
- `frontend/public/wine_data.bin`
- `frontend/public/wine_meta.json`

### Authoritative Requirements & Reference Designs:
- Read `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md` (R1, R3, Automated & Visual Verification).
- Read `c:\wine_review_dataviz\.agents\teamwork\PROJECT.md`.
- Read Explorer M2 deliverables:
  - `c:\wine_review_dataviz\.agents\teamwork\explorer_m2_1\exploration_report.md`
  - `c:\wine_review_dataviz\.agents\teamwork\explorer_m2_2\exploration_report.md`
  - `c:\wine_review_dataviz\.agents\teamwork\explorer_m2_3\exploration_report.md`
  - `c:\wine_review_dataviz\.agents\teamwork\explorer_m2_3\proposed_export_bin.py` (Drop-in implementation for export_bin.py)
  - `c:\wine_review_dataviz\.agents\teamwork\explorer_m2_3\proposed_main.py` (Drop-in implementation for main.py)

### Invariants & Non-Negotiable Contracts:
1. **Dense Embeddings (384D)**:
   - Shape `(N, 384)`.
   - L2 normalized (`norm == 1.0`).
   - High speed on CPU (dual TF-IDF + sommelier aroma lexicon + SVD or equivalent).
2. **Intra-Cluster 3D UMAP**:
   - `normalize_to_unit_sphere(coords, margin=0.95)`: centered at `(0, 0, 0)` and strictly `||r|| <= 0.95 <= 1.00001`.
   - `compute_intra_cluster_umap(...)`: outputs `(N, 3)` float32 array.
3. **Sensory Twins (Top-5 Nearest Neighbors)**:
   - Shape `(N, 5)` strictly `uint32` dtype.
   - Strictly 0 self-loops ($n_{i, m} \neq i$).
   - Distinct indices ($|\text{set}(n_i)| == 5$).
4. **Zero-Parse Binary Export (`wine_data.bin`)**:
   - 64-byte Header with magic `0x454E4957` ('WINE') and version 1.
   - Offsets: positions (`HEADER_SIZE`), scores (`HEADER_SIZE + 12N`), prices (`HEADER_SIZE + 16N`), clusters (`HEADER_SIZE + 20N`), regions (`HEADER_SIZE + 22N`), neighbors (`HEADER_SIZE + 24N`).
   - All offsets 4-byte aligned. Exact file size: `64 + 44*N` bytes (5,718,788 bytes for 129,971 records).
   - Generates companion `frontend/public/wine_meta.json`.

### Verification Steps:
1. Implement the 5 Python modules in `data_pipeline/`.
2. Run pytest: `python -m pytest tests/` and verify all tests pass (expect 80/80 or more passing).
3. Execute master pipeline: `python -m data_pipeline.main` to export `frontend/public/wine_data.bin` and `frontend/public/wine_meta.json`. Verify the binary file size is exactly 5,718,788 bytes and companion JSON exists.
4. Document all commands and results in `c:\wine_review_dataviz\.agents\teamwork\worker_m2\handoff.md`.
5. Send completion message back to orchestrator (`c9c79f42-c6c6-4389-8dbd-4889342e1823`).

## 2026-10-06T16:03:54Z
You are Worker M2 for the wine review 3D WebGL data visualization dashboard project.
Your working directory is c:\wine_review_dataviz\.agents\teamwork\worker_m2\
Read the authoritative user request at c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md, the master project plan at c:\wine_review_dataviz\.agents\teamwork\PROJECT.md, and your dispatch brief at c:\wine_review_dataviz\.agents\teamwork\worker_m2\DISPATCH.md.

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Your task: Implement Milestone 2 (Data Pipeline Enrichment, Geometry Reduction & Binary Serialization):
- Exclusively owned files:
  - data_pipeline/embedding.py
  - data_pipeline/umap_model.py
  - data_pipeline/neighbors.py
  - data_pipeline/export_bin.py
  - data_pipeline/main.py
  - frontend/public/wine_data.bin
  - frontend/public/wine_meta.json

- Consult Explorer reports and ready drop-in implementations:
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m2_1\exploration_report.md (Feature 5 & 6)
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m2_2\exploration_report.md (Feature 7)
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m2_3\exploration_report.md (Feature 8, 9 & CLI)
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m2_3\proposed_export_bin.py (Drop-in export_bin.py)
  - c:\wine_review_dataviz\.agents\teamwork\explorer_m2_3\proposed_main.py (Drop-in main.py)

- Steps:
  1. Implement data_pipeline/embedding.py (384D hybrid TF-IDF + aroma lexicon + TruncatedSVD).
  2. Implement data_pipeline/umap_model.py (Intra-cluster 3D coordinates, normalize_to_unit_sphere margin=0.95, compute_intra_cluster_umap).
  3. Implement data_pipeline/neighbors.py (compute_sensory_twins returning uint32 (N, 5), strictly 0 self-loops, distinct indices).
  4. Implement data_pipeline/export_bin.py (serialize_binary_payload, parse_binary_payload, build_companion_metadata, export_pipeline_assets).
  5. Implement data_pipeline/main.py (master CLI pipeline orchestrating steps 1-8).
  6. Run pytest: python -m pytest tests/
  7. Run master pipeline on real data: python -m data_pipeline.main (exports frontend/public/wine_data.bin and frontend/public/wine_meta.json). Verify binary file size is exactly 5,718,788 bytes.
  8. Deliver your handoff.md in your working directory and notify the parent orchestrator (c9c79f42-c6c6-4389-8dbd-4889342e1823) via send_message when complete.

