# Dispatch — Explorer M2-1 (Embeddings & 3D UMAP Reduction)

**Identity**: Explorer M2-1 (`teamwork_preview_explorer`)
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\explorer_m2_1`
**Parent**: Project Orchestrator (`c9c79f42-c6c6-4389-8dbd-4889342e1823`)

## Objective
Read `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md`, `c:\wine_review_dataviz\.agents\teamwork\PROJECT.md`, and `c:\wine_review_dataviz\TEST_READY.md`.
Investigate and design Milestone 2 Features 5 & 6 (`data_pipeline/embedding.py` and `data_pipeline/umap_model.py`):
1. Dense Vector Embeddings:
   - Combine description text and sommelier aroma bi-grams into dense semantic vectors (e.g. TF-IDF + TruncatedSVD 384D or SentenceTransformer `all-MiniLM-L6-v2` with fast SVD fallback).
   - Ensure execution time on CPU for 130,000 records is fast (<30s).
2. Intra-Cluster 3D UMAP Dimensionality Reduction:
   - Fit UMAP on embedding vectors to project each wine review into 3D internal coordinates $(u_x, u_y, u_z)$.
   - Normalize coordinates strictly within a unit sphere $\|r\| \le 1.0$ (centering at $(0, 0, 0)$, scaling max radius to $\le 1.0$).
   - Ensure contract in `tests/test_umap.py` passes.
3. Recommend concrete architecture, functions, and code layout in `exploration_report.md` and `handoff.md`.
Notify parent orchestrator via `send_message`.

## 2026-10-06T15:47:15Z
You are Explorer M2-1 for the wine review 3D WebGL data visualization dashboard project.
Your working directory is c:\wine_review_dataviz\.agents\teamwork\explorer_m2_1
Read ORIGINAL_REQUEST.md at c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md, PROJECT.md at c:\wine_review_dataviz\.agents\teamwork\PROJECT.md, and your dispatch brief at c:\wine_review_dataviz\.agents\teamwork\explorer_m2_1\DISPATCH.md.
Investigate and design Milestone 2 Features 5 & 6: Dense Vector Embeddings (data_pipeline/embedding.py) and 3D UMAP Dimensionality Reduction (data_pipeline/umap_model.py).
Ensure coordinates are normalized to unit spheres (||r|| <= 1.0) and tests in tests/test_umap.py pass.
Deliver exploration_report.md and handoff.md.
Send completion message to parent orchestrator (c9c79f42-c6c6-4389-8dbd-4889342e1823) via send_message.

