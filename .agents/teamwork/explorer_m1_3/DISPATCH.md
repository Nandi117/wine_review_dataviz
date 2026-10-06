# Dispatch — Explorer M1-3 (Dynamic Macro Clustering & TF-IDF Labeling)

**Identity**: Explorer M1-3 (`teamwork_preview_explorer`)
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_3`
**Parent**: Project Orchestrator (`c9c79f42-c6c6-4389-8dbd-4889342e1823`)

## Objective
Read `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md` and `c:\wine_review_dataviz\.agents\teamwork\PROJECT.md`.
Focus on Milestone 1 — Features 3 & 4: Dynamic Macro Clustering ($k$) & TF-IDF Auto-Labeling (`data_pipeline/clustering.py`):
1. Design the dynamic evaluation of optimal cluster count $k \in [8, 20]$:
   - Algorithm selection: `MiniBatchKMeans` with fixed random seed for reproducibility.
   - Validation metrics: Calinski-Harabasz score, Davies-Bouldin index, and subsampled Silhouette score.
   - Dynamic selection logic: Composite ranking or Calinski-Harabasz peak with inertia elbow fallback.
2. Design cluster profiling and TF-IDF auto-labeling:
   - Extract top distinguishing sommelier aroma bi-grams and descriptors per cluster.
   - Generate human-readable sommelier cluster titles (e.g., "Bold Oaked Reds", "Crisp Mineral Whites", etc.).
   - Compute cluster centroid statistics (average points, average price, dominant varieties).
3. Recommend concrete architecture, interfaces, and code structure in `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_3\exploration_report.md` and `handoff.md`.
Communicate completion back to orchestrator via `send_message`.

## 2026-10-06T15:08:24Z
You are Explorer M1-3 for the wine review 3D WebGL data visualization dashboard project.
Your working directory is c:\wine_review_dataviz\.agents\teamwork\explorer_m1_3
Read ORIGINAL_REQUEST.md at c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md, PROJECT.md at c:\wine_review_dataviz\.agents\teamwork\PROJECT.md, and your dispatch brief at c:\wine_review_dataviz\.agents\teamwork\explorer_m1_3\DISPATCH.md.
Investigate and design Milestone 1 Features 3 & 4: Dynamic Macro Clustering (k) & TF-IDF Auto-Labeling (data_pipeline/clustering.py).
- Design dynamic k evaluation (k in [8, 20]) using MiniBatchKMeans and ML metrics (Calinski-Harabasz, Davies-Bouldin, Silhouette) and TF-IDF aroma label generation.
- Deliver your report in exploration_report.md and handoff.md.
Send a completion message to parent orchestrator (c9c79f42-c6c6-4389-8dbd-4889342e1823) via send_message when complete.
