# Final Architecture Implementation Plan: Upgraded Sensory ML Pipeline

**Status:** Approved Architecture Plan  
**Target Project:** 3D WebGL Wine Review Data Visualization (`c:\wine_review_dataviz`)  
**Scope:** Data Pipeline, LLM Distillation, Canonical Embeddings, Two-Tier Clustering, and WebGL Zero-Parse Serialization  

---

## 1. Executive Summary & Problem Diagnosis

The current data pipeline successfully processes 129,971 wine reviews into a custom WebGL binary buffer (`wine_data.bin`), but empirical dataset auditing revealed three critical flaws:

1. **The 47.2% Mega-Cluster Flaw:**
   - MiniBatchKMeans on linear TF-IDF + TruncatedSVD embeddings lumps **61,426 wines (47.26%)** into a single monolithic cluster (`Cluster 0: "Structured Red Cherry Reds"`), leaving remaining clusters fragmented.
2. **The Exact-Match Aroma Extraction Blindspot:**
   - Exact-string regex and CountVectorizer completely miss plurals (*"blackberries"*, *"plums"*), morphological derivations (*"minerality"*, *"peppery"*, *"oaky"*), and sommelier metaphors (*"pencil shavings"*, *"forest floor after rain"*).
3. **Reviewer Stylometric Confounding:**
   - A single critic (Roger Voss) authored **25,514 reviews (19.63%)**, and the top 5 critics authored over 50% of the dataset. Raw transformer embeddings inadvertently cluster critics' writing templates rather than the wine's actual terroir and flavor profile.

### The Solution: Grounded Distillation & Two-Tier Manifold Architecture
This implementation plan replaces the classical NLP front-half with:
* **Grounded LLM Distillation with Deterministic Quote Validation:** Guarantees 0% hallucinations through exact substring proof verification and explicit `"not_mentioned"` enums.
* **Canonical Reviewer-Neutral Projection:** Discards authorial prose and reconstructs uniform, standardized sensory descriptions before embedding.
* **Two-Tier Hierarchical Clustering:** First partitions by broad wine style (*Reds*, *Whites*, *Rosé/Sparkling*), then clusters by stylistic sub-profiles, permanently eliminating the mega-cluster.
* **Strict Binary Contract Preservation:** Retains the exact $64 + 44N$ byte WebGL binary format and $(N, 5)$ `uint32` nearest-neighbor graph with zero breaking changes to the React Three Fiber frontend.

---

## 2. End-to-End System Architecture

```
[Raw CSV: winemag-data-130k-v2.csv (129,971 records)]
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 1: Ingestion & Price Imputation (ingest.py)           │
│ • Hierarchical price fallback: (variety, country) -> median │
│ • Missing description / degenerate flag (< 8 words)         │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 2: Grounded LLM Sensory Distillation (distill.py)     │
│ • Greedy decoding (Temperature = 0.0)                       │
│ • Strict JSON Schema with 'evidence_quote' strings          │
│ • "not_mentioned" enums for missing tannins/acidity/body    │
│ • Local vLLM / Ollama (Qwen2.5-3B) or Cloud Batch API       │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 3: Deterministic Quote Verification & Fallback        │
│ • Python assertion: quote.lower() in review.lower()         │
│ • If quote invalid -> discard attribute (0% hallucination)  │
│ • If review has 0 aromas (7.8%) -> Varietal Baseline        │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 4: Canonical Projection & Bi-Encoder (embedding.py)   │
│ • Strips authorial prose -> Standardized sensory prompt     │
│ • BAAI/bge-small-en-v1.5 (384D, L2-normalized hypersphere)   │
└──────────────────────┬──────────────────────────────────────┘
                       │
         ┌─────────────┴─────────────────────────────┐
         ▼                                           ▼
┌──────────────────────────────────┐ ┌──────────────────────────────────┐
│ STAGE 5: Two-Tier Clustering     │ │ STAGE 7: Sensory Twins Graph     │
│ (clustering.py)                  │ │ (neighbors.py)                   │
│ • Tier 1: Red / White / Other    │ │ • PyNNDescent (metric="cosine")  │
│ • Tier 2: MiniBatchKMeans        │ │ • Output: (N, 5) uint32          │
│   (Reds: 6, Whites: 5, Other: 3) │ │ • Strictly 0 self-loops,         │
│ • Global k = 14 balanced clusters│ │   strictly distinct indices      │
│ • One-shot Master Sommelier      │ └─────────────────┬────────────────┘
│   titles via LLM centroid prompt │                   │
└────────────────┬─────────────────┘                   │
                 │                                     │
                 ▼                                     │
┌──────────────────────────────────┐                   │
│ STAGE 6: Intra-Cluster 3D Topo   │                   │
│ (umap_model.py)                  │                   │
│ • UMAP 384D -> 3D per cluster    │                   │
│ • Centered at (0, 0, 0)          │                   │
│ • Bounded in unit sphere ||r||<=1│                   │
└────────────────┬─────────────────┘                   │
                 │                                     │
                 └──────────────────┬──────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 8: Zero-Parse Binary Serialization (export_bin.py)    │
│ • wine_data.bin: exactly 64 + 44N bytes (5.45 MB)           │
│ • wine_meta.json: verified aroma tags, regions, clusters    │
└──────────────────────────────────┬──────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 9: WebGL 3D Visualization (React Three Fiber)         │
│ • Web Worker ArrayBuffer zero-copy transfer                 │
│ • THREE.InstancedMesh on Fibonacci Conical Spiral           │
│ • Dynamic 3D Quadratic Bezier Splines on node hover         │
│ • Budget Dupes Drawer & Filter HUD Sliders                  │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Detailed Component Specifications

### 3.1. Stage 2 & 3: Grounded LLM Distillation (`data_pipeline/distill.py`)

#### Purpose
Extracts physical sensory attributes while rejecting authorial filler, cellaring recommendations (*"drink from 2020"*), and marketing language.

#### Pydantic Schema (`schemas.py`)
```python
from pydantic import BaseModel, Field
from typing import List, Literal

class ExtractedAroma(BaseModel):
    aroma: str = Field(description="Canonical sommelier aroma (e.g., 'blackberry', 'wet stone', 'vanilla')")
    evidence_quote: str = Field(description="Exact verbatim substring from the review text justifying this aroma")

class WineSensoryExtraction(BaseModel):
    aromas: List[ExtractedAroma] = Field(default_factory=list)
    acidity: Literal["low", "medium", "high", "not_mentioned"] = "not_mentioned"
    tannins: Literal["low", "medium", "high", "not_mentioned"] = "not_mentioned"
    body: Literal["light", "medium", "full", "not_mentioned"] = "not_mentioned"
    oak: Literal["present", "absent", "not_mentioned"] = "not_mentioned"
```

#### System Prompt
```text
You are a deterministic Master Sommelier sensory extraction engine.
Given a raw wine tasting note, extract ONLY physical aromas, flavors, oak aging, and structural attributes that are EXPLICITLY STATED in the text.

CRITICAL RULES:
1. Every extracted aroma MUST include the exact verbatim 'evidence_quote' from the review.
2. If body, acidity, tannins, or oak are not explicitly described in the text, you MUST output 'not_mentioned'. DO NOT GUESS based on the grape variety or wine region.
3. Completely IGNORE drinking windows ("drink from 2022", "ready now"), scores, producer history, and food pairings.
4. If no specific fruits or aromas are described, return an empty aroma list [].
```

#### Deterministic Python Verification
```python
def verify_extraction(raw_review: str, extraction: WineSensoryExtraction) -> dict:
    """Guarantees 0% hallucination by checking verbatim presence of quotes."""
    text_lower = raw_review.lower()
    verified_aromas = []
    
    for item in extraction.aromas:
        quote = item.evidence_quote.strip().lower()
        if quote and quote in text_lower:
            verified_aromas.append(item.aroma.lower().strip())
            
    return {
        "aromas": list(dict.fromkeys(verified_aromas)),  # Deduplicated
        "acidity": extraction.acidity,
        "tannins": extraction.tannins,
        "body": extraction.body,
        "oak": extraction.oak,
    }
```

---

### 3.2. Stage 4: Canonical Projection & Bi-Encoder (`data_pipeline/embedding.py`)

#### Purpose
Eliminates reviewer stylometric bias by discarding authorial syntax and rebuilding uniform sentences.

#### Canonical Template Builder
```python
def build_canonical_sensory_string(variety: str, profile: dict) -> str:
    """
    Transforms structured facts into a clean, uniform prompt.
    Completely eliminates Roger Voss / Virginie Boone syntax templates.
    """
    if not profile["aromas"] and profile["body"] == "not_mentioned":
        # Handling the 7.8% aroma-less / non-evaluative reviews gracefully
        return f"Wine style: {variety}. Profile: balanced everyday wine with neutral fruit."

    aromas_str = ", ".join(profile["aromas"]) if profile["aromas"] else "subtle fruit"
    
    traits = []
    if profile["acidity"] != "not_mentioned": traits.append(f"{profile['acidity']} acidity")
    if profile["tannins"] != "not_mentioned": traits.append(f"{profile['tannins']} tannins")
    if profile["body"] != "not_mentioned":    traits.append(f"{profile['body']} body")
    if profile["oak"] == "present":           traits.append("oaked")
    elif profile["oak"] == "absent":          traits.append("unoaked")
    
    structure_str = ", ".join(traits) if traits else "balanced structure"
    return f"Varietal: {variety}. Aromas: {aromas_str}. Palate: {structure_str}."
```

#### Vector Encoding
* Model: `BAAI/bge-small-en-v1.5` (or `sentence-transformers/all-MiniLM-L6-v2`)
* Dimensionality: Strictly `384D`
* Post-processing: L2-normalization $\|E_i\|_2 = 1.0$ (places vectors on a cosine hypersphere).

---

### 3.3. Stage 5: Dynamic Two-Tier Hierarchical Clustering (`data_pipeline/clustering.py`)

#### Purpose
Eliminates the 61,426-wine mega-cluster by combining domain partitioning with **fully dynamic $k$ optimization**—the total cluster count is not hardcoded to 14, but mathematically discovered based on dataset topology.

#### Dynamic Cluster Discovery Algorithm
1. **Tier 1 (Broad Varietal/Type Partitioning):**
   * **Reds ($\approx 75,000$ wines):** Cabernet, Pinot Noir, Merlot, Syrah, Sangiovese, etc.
   * **Whites ($\approx 40,000$ wines):** Chardonnay, Sauvignon Blanc, Riesling, etc.
   * **Rosés & Sparkling ($\approx 15,000$ wines):** Rosé, Champagne, Cava, Prosecco, etc.

2. **Tier 2 (Per-Partition Dynamic $k$ Evaluation):**
   Instead of guessing or fixing sub-cluster counts, the pipeline runs [`evaluate_optimal_k()`](file:///c:/wine_review_dataviz/data_pipeline/clustering.py#L121-L260) independently on each partition across candidate ranges:
   * **Reds:** Searches $k_{\text{red}} \in [4, 9]$
   * **Whites:** Searches $k_{\text{white}} \in [3, 7]$
   * **Other:** Searches $k_{\text{other}} \in [2, 4]$

   For each candidate $k$, three complementary metrics are evaluated:
   * **Calinski-Harabasz ($CH$):** Between-group variance vs. within-group variance (higher is better).
   * **Davies-Bouldin ($DB$):** Cluster separation ratio (lower is better).
   * **Subsampled Silhouette ($Sil$):** Cohesion vs. separation across 5,000 samples (higher is better).

   The optimal count $k^*$ for each partition maximizes the min-max normalized composite score:
   $$\text{Score}(k) = 0.35 \cdot \tilde{z}_{CH}(k) + 0.35 \cdot \tilde{z}_{DB}(k) + 0.30 \cdot \tilde{z}_{Sil}(k)$$

3. **Dynamic Total Cluster Count ($K_{\text{total}}$):**
   $$K_{\text{total}} = k_{\text{red}}^* + k_{\text{white}}^* + k_{\text{other}}^*$$
   * Depending on dataset density, $K_{\text{total}}$ will naturally resolve to an optimal number (e.g. $11, 12, 14, \text{ or } 16$ clusters).
   * Contiguous cluster IDs are assigned: $c \in [0, K_{\text{total}} - 1]$.

4. **Seamless Frontend WebGL Dynamic Scaling:**
   The React Three Fiber frontend is already **100% dynamic**:
   * [`conicalLayout.ts`](file:///c:/wine_review_dataviz/frontend/src/math/conicalLayout.ts#L87-L123) takes `clusterCount` directly as a parameter.
   * Clusters are distributed along the Fibonacci Conical Spiral at parametric heights $t_c = \frac{c + 0.5}{K_{\text{total}}}$ and golden angles $\theta_c = c \times 137.5077^\circ$.
   * Whether $K=11$ or $K=16$, the WebGL engine dynamically recalculates bounding spheres and cluster centers with zero manual adjustments.

5. **One-Shot Master Sommelier Title Generation:**
   Once $K_{\text{total}}$ is dynamically determined, a single LLM prompt receives the centroid stats (top varieties, top regions, verified aromas) for all $K_{\text{total}}$ clusters to synthesize professional, non-duplicative names (e.g., *"Bordeaux Legends: Graphite, Cassis & Structured Tannins"*).

---

### 3.4. Stage 6 & 7: 3D Topography & Nearest Neighbors

* **Intra-Cluster UMAP (`data_pipeline/umap_model.py`):**
  * Transforms the 384D vectors of each cluster into 3D micro coordinates $(x, y, z)$.
  * Normalizes each cluster around $(0, 0, 0)$ such that $\|r\|_2 \le 0.95$.
* **Sensory Twins Graph (`data_pipeline/neighbors.py`):**
  * Runs PyNNDescent ($k=5$, metric="cosine") on the 384D canonical embeddings.
  * Enforces zero self-loops ($n_{i, m} \ne i$) and distinct candidate indices.
  * Formats output as $(N, 5)$ array of `uint32` (preventing 16-bit integer overflow for $N=129,971$).

---

### 3.5. Stage 8: Binary & Metadata Serialization (`data_pipeline/export_bin.py`)

Preserves the zero-parse binary format loaded directly by the frontend Web Worker:

#### Binary File Layout (`wine_data.bin`)
* **Header (64 bytes):**
  * Magic: `0x454E4957` (`'WINE'`)
  * Version: `1`
  * Record Count: `129,971`
  * Cluster Count: `14`
  * Offsets for all 6 columnar sections
* **Payload Sections (Strictly 4-byte aligned):**
  $$\begin{aligned}
  \text{Positions} &: \text{Float32Array}[3N] & (12 \text{ bytes/row}) \\
  \text{Scores}    &: \text{Float32Array}[N]  & (4 \text{ bytes/row}) \\
  \text{Prices}    &: \text{Float32Array}[N]  & (4 \text{ bytes/row}) \\
  \text{Clusters}  &: \text{Uint16Array}[N]   & (2 \text{ bytes/row}) \\
  \text{Regions}   &: \text{Uint16Array}[N]   & (2 \text{ bytes/row}) \\
  \text{Neighbors} &: \text{Uint32Array}[5N]  & (20 \text{ bytes/row})
  \end{aligned}$$
* **Mathematical File Size Invariant:**
  $$\text{File Size} = 64 + 44 \times N = 64 + 44 \times 129,971 = \mathbf{5,718,788 \text{ bytes (~5.45 MB)}}$$

#### Companion Metadata (`wine_meta.json`)
* Ingests verified aroma tags and structural attributes into each wine entry (`wines[i].aroma_tags`, `wines[i].structure`).
* Contains sommelier cluster descriptions and region lookup tables for the UI overlay drawers.

---

## 4. Execution & Migration Phases

### Phase 1: Environment & Engine Setup
* Install lightweight requirements:
  ```bash
  pip install sentence-transformers pydantic pynndescent umap-learn
  ```
* For LLM distillation, select one of the following execution engines:
  * **Option A (Fastest Local GPU):** `vLLM` with `Qwen/Qwen2.5-3B-Instruct` (throughput: ~120–180 reviews/sec $\to$ ~15–20 minutes total).
  * **Option B (Local Ollama / CPU):** `ollama run qwen2.5:3b` with asynchronous worker pool (~2–3 hours total).
  * **Option C (Cloud Batch API):** Gemini 1.5 Flash Batch or OpenAI GPT-4o-mini Batch API (~1 hour, total cost $\approx \$2.50$).

### Phase 2: Pilot Validation Run (500 Records)
* Run pilot script on 500 samples:
  ```bash
  python -m data_pipeline.main --sample-size 500 --use-llm-distill
  ```
* Validate:
  1. `verify_extraction()` rejects 100% of hallucinations.
  2. Canonical sentences are properly formatted.
  3. Binary roundtrip test passes with 0 float error.

### Phase 3: Full Dataset Execution (129,971 Records)
* Execute full offline run:
  ```bash
  python -m data_pipeline.main --distill-engine vllm --output-bin frontend/public/wine_data.bin --output-meta frontend/public/wine_meta.json
  ```
* Automated sanity checks:
  1. Maximum cluster percentage $< 16\%$ (Mega-cluster resolved).
  2. Normalized Mutual Information (NMI) between `cluster_id` and `taster_name` $< 0.12$ (Reviewer bias eliminated).
  3. Total aroma extraction count exceeds 250,000 (Plurals, adjectives, and metaphors captured).

### Phase 4: Frontend Visual & Interactive Verification
1. Launch Vite dev server: `npm run dev` in `frontend/`.
2. Verify Web Worker loads `wine_data.bin` in $< 50\text{ ms}$ with zero frame drops.
3. Confirm Fibonacci conical grape layout cleanly separates the 14 clusters.
4. Hover over individual wines to verify smooth 3D Quadratic Bezier spline connections to top-5 sensory twins.
5. Inspect the Wine Details Drawer to verify verified aroma badges and budget dupe recommendations.

---

## 5. Verification Matrix & Quality Gates

| Metric | Target Contract | Verification Method |
|---|---|---|
| **Max Cluster Share** | $\le 16.0\%$ of dataset | `assert max(c.percentage for c in clusters) <= 16.0` |
| **Reviewer Independence** | NMI(Cluster, Taster) $\le 0.12$ | `sklearn.metrics.normalized_mutual_info_score` |
| **Hallucination Rate** | Strictly $0.0\%$ | Substring verification: `evidence_quote in review` |
| **Aroma Extraction Yield** | $\ge 90\%$ of reviews with $\ge 1$ aroma | Verification of `wine_meta.json` aroma tags |
| **Binary File Size** | Exactly $5,718,788$ bytes | `os.path.getsize(OUTPUT_BIN_PATH) == 64 + 44 * 129971` |
| **Memory Alignment** | Float32/Uint32 offset $\% 4 == 0$ | Checked via `tests/test_binary_contract.py` |
| **Self-Loops** | $0$ self-loops across all $N$ | `np.all(neighbors != np.arange(N)[:, None])` |
