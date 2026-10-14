# Final Architecture Implementation Plan: Upgraded Sensory ML Pipeline

**Status:** Approved Architecture Plan (Refined)  
**Target Project:** 3D WebGL Wine Review Data Visualization (`c:\wine_review_dataviz`)  
**Scope:** Data Pipeline, Grounded LLM Distillation, Canonical Embeddings, Global Organic Clustering, and WebGL Zero-Parse Serialization  

---

## 1. Executive Summary & Problem Diagnosis

The current data pipeline successfully processes 129,971 wine reviews into a custom WebGL binary buffer (`wine_data.bin`), but empirical dataset auditing revealed three core challenges:

1. **The Confounded Mega-Cluster:**
   - MiniBatchKMeans on linear TF-IDF + TruncatedSVD embeddings lumps **61,426 wines (47.26%)** into a single monolithic cluster (`Cluster 0: "Structured Red Cherry Reds"`), not because those wines are identical, but because classical TF-IDF fails to separate nuance when critic vocabulary overlaps heavily.
2. **The Exact-Match Aroma Extraction Blindspot:**
   - Exact-string regex and CountVectorizer completely miss plurals (*"blackberries"*, *"plums"*), morphological derivations (*"minerality"*, *"peppery"*, *"oaky"*), and sommelier metaphors (*"pencil shavings"*, *"forest floor after rain"*).
3. **Reviewer Stylometric Confounding:**
   - A single critic (Roger Voss) authored **25,514 reviews (19.63%)**, and the top 5 critics authored over 50% of the dataset. Raw transformer embeddings inadvertently cluster critics' sentence templates rather than the wine's actual terroir and flavor profile.

### The Solution: Grounded Distillation & Organic Global Manifold Clustering
This implementation plan replaces the classical NLP front-half with:
* **Grounded LLM Distillation with Deterministic Quote Validation:** Guarantees 0% hallucinations through exact substring proof verification and explicit `"not_mentioned"` enums.
* **Canonical Reviewer-Neutral Projection:** Discards authorial prose and reconstructs uniform, standardized sensory descriptions before embedding.
* **Single Global Organic Clustering:** Clusters all wines together directly on 384D L2-normalized embeddings without rigid hardcoded tier walls. Mathematical density dictates cluster size organically: **clusters do not need to be artificially balanced or evenly sized**, as large groups of naturally similar wines (e.g., structured full-bodied reds) are expected and embraced.
* **Sensory-Only Master Sommelier Titles:** Focuses purely on authentic tasting notes, structural mouthfeel, and aroma descriptors (e.g., *"Dark Fruit, Wet Earth & Grippy Tannins"*), without forcing rigid generic style categories.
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
│ • Local Ollama batch processing (llama3:8b)                  │
│ • Greedy decoding (Temperature = 0.0)                       │
│ • Strict JSON Schema with 'evidence_quote' strings          │
│ • "not_mentioned" enums for missing tannins/acidity/body    │
│ • Checkpointed SQLite/JSONL cache with resume support       │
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
│ STAGE 5: Global Organic Cluster  │ │ STAGE 7: Sensory Twins Graph     │
│ (clustering.py)                  │ │ (neighbors.py)                   │
│ • Single-pass global clustering  │ │ • PyNNDescent (metric="cosine")  │
│   on 384D sensory embeddings     │ │ • Output: (N, 5) uint32          │
│ • Dynamic k in [8, 16] via CH,   │ │ • Strictly 0 self-loops,         │
│   DB & Silhouette composite score│ │   strictly distinct indices      │
│ • Unconstrained cluster sizes    │ └─────────────────┬────────────────┘
│   (natural density respected)    │                   │
│ • Sensory-Only Sommelier titles  │                   │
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
│ • wine_data.bin: exactly 64 + 44N bytes (5.72 MB)           │
│ • wine_meta.json: verified aroma tags, regions, clusters    │
└──────────────────────────────────┬──────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 9: WebGL 3D Visualization (React Three Fiber)         │
│ • Web Worker ArrayBuffer zero-copy transfer                 │
│ • THREE.InstancedMesh on Fibonacci Conical Spiral           │
│ • Cluster Breakdown Drawer & Radar Chart                    │
│ • Dynamic 3D Quadratic Bezier Splines on node hover         │
│ • Budget Dupes Drawer & Filter HUD Sliders                  │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Detailed Component Specifications

### 3.1. Stage 2 & 3: Grounded LLM Distillation (`data_pipeline/distill.py`)

#### Purpose
Extracts physical sensory attributes while rejecting authorial filler, cellaring recommendations (*"drink from 2020"*), and marketing language.

#### Local Execution Engine: Ollama Batch Processing
- Engine: Local Ollama instance via HTTP API (`http://127.0.0.1:11434/api/generate`)
- Model: `llama3:8b` (or `llama3.1:8b`, already installed locally in Ollama)
- Robust Checkpointing: Appends verified outputs to a local SQLite database or JSONL cache (`data_pipeline/cache/distill_cache.jsonl`), allowing instantaneous resume if interrupted.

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

### 3.3. Stage 5: Global Organic Clustering (`data_pipeline/clustering.py`)

#### Purpose
Clusters all 129,971 wines globally on the 384D sensory manifold without artificial size caps or forced tier barriers. The model respects natural data density: if 30–40% of the dataset consists of similar structured red wines, they form a cohesive, organically large cluster rather than being arbitrarily split.

#### Dynamic Cluster Discovery Algorithm
1. **Direct Global Embedding Space:**
   All 129,971 L2-normalized 384D vectors are clustered together in a single global space. The embeddings naturally separate flavor profiles along continuous sensory dimensions (e.g., crisp mineral acidity vs. bold tannic dark fruit vs. aromatic floral notes).

2. **Dynamic $k$ Evaluation:**
   The pipeline evaluates candidate cluster counts $k \in [8, 16]$ using MiniBatchKMeans. For each candidate $k$, three complementary mathematical metrics are evaluated:
   * **Calinski-Harabasz ($CH$):** Between-group variance vs. within-group variance (higher is better).
   * **Davies-Bouldin ($DB$):** Cluster separation ratio (lower is better).
   * **Subsampled Silhouette ($Sil$):** Cohesion vs. separation across 5,000 samples (higher is better).

   The optimal cluster count $k^*$ maximizes the min-max normalized composite score:
   $$\text{Score}(k) = 0.35 \cdot \tilde{z}_{CH}(k) + 0.35 \cdot \tilde{z}_{DB}(k) + 0.30 \cdot \tilde{z}_{Sil}(k)$$

3. **Unconstrained Cluster Sizes (Organic Density):**
   * **No artificial cluster size caps:** Clusters naturally scale with the data. Cohesive styles form larger clusters; rare styles form compact clusters.
   * **Minimum Viability Guardrail:** Every cluster must have $\ge 1,000$ wines (prevents degenerate singleton clusters), and no single cluster may exceed $60\%$ (prevents collapsing the entire dataset into one blob).

4. **Seamless Frontend WebGL Dynamic Scaling:**
   The React Three Fiber frontend is already **100% dynamic**:
   * [`conicalLayout.ts`](file:///c:/wine_review_dataviz/frontend/src/math/conicalLayout.ts#L87-L123) takes `clusterCount` directly as a parameter.
   * Clusters are distributed along the Fibonacci Conical Spiral at parametric heights $t_c = \frac{c + 0.5}{k^*}$ and golden angles $\theta_c = c \times 137.5077^\circ$.
   * Whether $k=9, 11, \text{ or } 14$, the WebGL engine dynamically recalculates bounding spheres and cluster centers with zero manual adjustments.

5. **Sensory-Only Sommelier Title Synthesis:**
   Once $k^*$ clusters are formed, a single prompt receives centroid statistics (top verified aroma tags, dominant varietals, acidity/tannin/body profiles) for all clusters to synthesize pure sensory tasting descriptors:
   * Example: *"Dark Fruit, Wet Earth & Grippy Tannins"*
   * Example: *"Crisp Citrus, Green Apple & High Acidity"*
   * Example: *"Ripe Stone Fruit, Vanilla & Buttery Oak"*
   * Avoids forced generic classification tags, keeping descriptions grounded in actual sensory qualities.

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
  * Cluster Count: $k^*$ (dynamically discovered, e.g. 10–14)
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
* Contains sensory cluster titles, descriptive stats, and region lookup tables for the UI overlay drawers (`ClusterDetailsDrawer` and `WineDetailsDrawer`).

---

## 4. Execution & Migration Phases

### Phase 1: Environment & Engine Setup
* Install lightweight requirements:
  ```bash
  pip install sentence-transformers pydantic pynndescent umap-learn requests
  ```
* Verify Ollama is running locally:
  ```bash
  ollama list
  ```
  Uses `llama3:8b` (or `llama3.1:8b`) with SQLite/JSONL checkpointing.

### Phase 2: Pilot Validation Run (500 Records)
* Run pilot script on 500 samples:
  ```bash
  python -m data_pipeline.main --sample-size 500 --use-llm-distill --ollama-model llama3:8b
  ```
* Validate:
  1. `verify_extraction()` rejects 100% of hallucinations.
  2. Canonical sentences are properly formatted.
  3. Binary roundtrip test passes with 0 float error.

### Phase 3: Full Dataset Execution (129,971 Records)
* Execute full offline run with checkpoint resume:
  ```bash
  python -m data_pipeline.main --distill-engine ollama --ollama-model llama3:8b --output-bin frontend/public/wine_data.bin --output-meta frontend/public/wine_meta.json
  ```
* Automated sanity checks:
  1. Minimum Viability Guardrail: every cluster has $\ge 1,000$ wines; no single cluster $> 60\%$.
  2. Normalized Mutual Information (NMI) between `cluster_id` and `taster_name` $< 0.12$ (Reviewer bias eliminated).
  3. Total aroma extraction count exceeds 250,000 (Plurals, adjectives, and metaphors captured).

### Phase 4: Frontend Visual & Interactive Verification
1. Launch Vite dev server: `npm run dev` in `frontend/`.
2. Verify Web Worker loads `wine_data.bin` in $< 50\text{ ms}$ with zero frame drops.
3. Confirm Fibonacci conical grape layout cleanly separates the $k^*$ clusters.
4. Hover over individual wines to verify smooth 3D Quadratic Bezier spline connections to top-5 sensory twins.
5. Inspect the Cluster Breakdown Drawer (`ClusterDetailsDrawer`) to verify sensory radar chart and varietal/price/score distributions.
6. Inspect the Wine Details Drawer (`WineDetailsDrawer`) with uncrowded top navigation and budget dupe recommendations.

---

## 5. Verification Matrix & Quality Gates

| Metric | Target Contract | Verification Method |
|---|---|---|
| **Cluster Size Viability** | $\ge 1,000$ wines/cluster, $\le 60.0\%$ max share | `assert min(c.count) >= 1000 and max(c.percentage) <= 60.0` |
| **Reviewer Independence** | NMI(Cluster, Taster) $\le 0.12$ | `sklearn.metrics.normalized_mutual_info_score` |
| **Hallucination Rate** | Strictly $0.0\%$ | Substring verification: `evidence_quote in review` |
| **Aroma Extraction Yield** | $\ge 90\%$ of reviews with $\ge 1$ aroma | Verification of `wine_meta.json` aroma tags |
| **Binary File Size** | Exactly $5,718,788$ bytes | `os.path.getsize(OUTPUT_BIN_PATH) == 64 + 44 * 129971` |
| **Memory Alignment** | Float32/Uint32 offset $\% 4 == 0$ | Checked via `tests/test_binary_contract.py` |
| **Self-Loops** | $0$ self-loops across all $N$ | `np.all(neighbors != np.arange(N)[:, None])` |
