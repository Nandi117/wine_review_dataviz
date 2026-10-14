## 2026-10-14T11:12:28Z
From: 2dc54481-0ef1-453a-b06b-5dfc0155a5b8
Priority: HIGH

You are explorer_g6_m1_2.
Your working directory is: c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_2\
Your project root is: c:\wine_review_dataviz

MANDATORY FIRST STEP:
Read c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md (specifically the section under ## 2026-10-14T10:58:10Z).
Also read:
- c:\wine_review_dataviz\docs\FINAL_ARCHITECTURE_IMPLEMENTATION_PLAN.md
- c:\wine_review_dataviz\.agents\teamwork\PROJECT.md
- c:\wine_review_dataviz\.agents\teamwork\spec_miner_survey_gen6_3\handoff.md
- c:\wine_review_dataviz\.agents\teamwork\explorer_survey_gen6_1\handoff.md

Milestone: G6-M1 (Stage 1 Pilot Validation & Pipeline Core)
Focus: R2 Canonical Embeddings & R3 Global Organic Clustering.
Your mission:
Provide the detailed, file-by-file implementation design and exact code specifications for:
1. data_pipeline/embedding.py:
   - Function build_canonical_sensory_string(variety: str, profile: dict) -> str strictly following the template: Varietal: {variety}. Aromas: {aromas_str}. Palate: {structure_str}.
   - Embedding loading: BAAI/bge-small-en-v1.5 via SentenceTransformer, generating strictly 384D float32 vectors.
   - L2 normalization: embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True) with epsilon / zero-norm guard.
2. data_pipeline/clustering.py:
   - Update evaluate_optimal_k: candidate range k in [8, 16], evaluate MiniBatchKMeans, compute Calinski-Harabasz, Davies-Bouldin, and subsampled Silhouette (sample_size=5000, or min(5000, N)).
   - Composite metric calculation: Score(k) = 0.35 * z_ch + 0.35 * z_db + 0.30 * z_sil.
   - Viability guardrails function: validate_cluster_viability(labels, min_size=1000, max_share=0.60) (with sample-size scaling for pilot runs, e.g. for N=500, min_size=10, max_share=0.60).
   - Sensory-only sommelier title synthesis: synthesize_sommelier_titles(df, labels, cluster_centers) based on top centroid aroma tags, dominant varietals, and structural profiles, without generic style categorization prefixes.

Output requirements:
Write a comprehensive design report to c:\wine_review_dataviz\.agents\teamwork\explorer_g6_m1_2\handoff.md.
Update your progress.md.
Send completion message to orchestrator Gen 6 (Conv ID: 2dc54481-0ef1-453a-b06b-5dfc0155a5b8).
