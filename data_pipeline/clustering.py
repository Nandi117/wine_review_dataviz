"""
data_pipeline/clustering.py

R3: Single-Pass Global Organic Clustering (k in [8, 16]) & Sensory-Only Sommelier Auto-Labeling.
- Single global pass on 384D L2-normalized cosine hypersphere.
- Dynamic k discovery in [8, 16] optimizing composite score:
  Score(k) = 0.35 * z_ch + 0.35 * z_db + 0.30 * z_sil
- Subsampled Silhouette metric across min(5000, N) samples for fast evaluation.
- Cluster viability guardrails: min_size >= 1000 wines (pilot scaled), max_share <= 60%.
- Reviewer independence calculation: compute_reviewer_nmi(cluster_ids, critics).
- Sensory-only sommelier titles synthesized from centroid verified aromas, dominant grape
  varieties, and structural profiles (e.g., "Dark Fruit, Wet Earth & Grippy Tannins").
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

import numpy as np
import pandas as pd
from scipy.sparse import issparse
from sklearn.cluster import MiniBatchKMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    adjusted_mutual_info_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    normalized_mutual_info_score,
    silhouette_score,
)

from data_pipeline.config import (
    CLUSTERING_RANDOM_STATE,
    DEFAULT_K_CLUSTERS,
    K_MAX,
    K_MIN,
    MINIBATCH_MAX_ITER,
    MINIBATCH_N_INIT,
    MINIBATCH_SIZE,
    PILOT_MIN_CLUSTER_SIZE,
    PROD_MAX_CLUSTER_SHARE,
    PROD_MIN_CLUSTER_SIZE,
    RECORD_COUNT,
    SILHOUETTE_SAMPLE_SIZE,
)

logger = logging.getLogger(__name__)

WINE_DOMAIN_STOPWORDS: Set[str] = {
    "wine", "wines", "flavor", "flavors", "aroma", "aromas", "palate",
    "finish", "drink", "offers", "shows", "notes", "hints", "sample",
    "bottling", "blend", "good", "give", "gives", "little", "bit",
    "touch", "ready", "now", "style", "years", "long", "made", "much",
    "well", "also", "come", "comes", "makes", "full", "great", "quite",
    "character", "crisp", "fresh", "dry", "sweet", "soft", "light",
}

WHITE_VARIETIES: Set[str] = {
    "chardonnay", "sauvignon blanc", "riesling", "pinot gris", "pinot grigio",
    "white blend", "gewurztraminer", "viognier", "chenin blanc",
    "gruner veltliner", "albarino", "glera", "torrontes", "vermentino",
    "moscato", "semillon", "sauvignon", "cortese", "trebbiano",
    "pinot blanc", "arneis", "garganega", "melon",
}

RED_VARIETIES: Set[str] = {
    "pinot noir", "cabernet sauvignon", "red blend", "bordeaux-style red blend",
    "syrah", "merlot", "sangiovese", "nebbiolo", "tempranillo", "malbec",
    "shiraz", "zinfandel", "cabernet franc", "grenache", "barbera", "gamay",
    "primitivo", "petite sirah", "touriga nacional", "corvina", "aglianico",
    "mourvedre", "carmenere", "tannat", "nero d'avola", "monastrell",
}

ROSE_VARIETIES: Set[str] = {"rose", "rosé"}
SPARKLING_VARIETIES: Set[str] = {"sparkling blend", "champagne blend", "prosecco", "cava", "franciacorta"}


def classify_wine_category(variety_series: pd.Series) -> str:
    """Classifies dominant wine color/category for a cluster."""
    var_lower = variety_series.dropna().astype(str).str.lower()
    total = len(var_lower)
    if total == 0:
        return "Blends"

    reds = sum(var_lower.apply(lambda v: any(r in v for r in RED_VARIETIES)))
    whites = sum(var_lower.apply(lambda v: any(w in v for w in WHITE_VARIETIES)))
    roses = sum(var_lower.apply(lambda v: any(ro in v for ro in ROSE_VARIETIES)))
    sparkling = sum(var_lower.apply(lambda v: any(sp in v for sp in SPARKLING_VARIETIES)))

    if reds / total >= 0.50:
        return "Reds"
    if whites / total >= 0.50:
        return "Whites"
    if roses / total >= 0.30:
        return "Rosés"
    if sparkling / total >= 0.30:
        return "Sparkling"
    return "Blends"


def synthesize_cluster_title(
    dominant_type: str,
    top_aromas: List[Dict[str, Any]],
    dominant_variety: str,
    avg_points: float,
    avg_price: float,
) -> str:
    """Legacy helper: Synthesizes human-readable sommelier cluster title."""
    terms_str = " ".join([a.get("term", "") for a in top_aromas]).lower()

    has_oak = any(t in terms_str for t in ["oak", "wood", "vanilla", "cedar", "toast", "tobacco", "cigar"])
    has_tannic = any(t in terms_str for t in ["tannin", "firm", "structure", "cassis", "dark fruit", "blackberry"])
    has_citrus = any(t in terms_str for t in ["citrus", "lemon", "lime", "grapefruit", "tangerine"])
    has_crisp = any(t in terms_str for t in ["crisp", "acidity", "fresh", "green apple", "bright", "mineral"])
    has_tropical = any(t in terms_str for t in ["tropical", "pineapple", "mango", "guava", "melon"])
    has_stone_fruit = any(t in terms_str for t in ["peach", "pear", "nectarine", "apricot", "apple"])
    has_red_fruit = any(t in terms_str for t in ["cherry", "red fruit", "raspberry", "strawberry", "cranberry"])
    has_earth_spice = any(t in terms_str for t in ["earth", "underbrush", "spice", "clove", "pepper", "herb"])

    if avg_price >= 45.0 or avg_points >= 90.0:
        prefix = "Opulent" if dominant_type == "Whites" else "Bold"
    elif has_tannic and dominant_type == "Reds":
        prefix = "Structured"
    elif has_crisp or has_citrus:
        prefix = "Crisp"
    elif has_oak:
        prefix = "Rich"
    elif has_earth_spice:
        prefix = "Earthy"
    elif has_red_fruit and dominant_type == "Reds":
        prefix = "Silky"
    elif has_tropical or has_stone_fruit:
        prefix = "Lush"
    else:
        prefix = "Classic"

    if has_oak:
        aroma = "Oaked"
    elif has_citrus and has_crisp:
        aroma = "Citrus & Mineral"
    elif has_tropical:
        aroma = "Tropical Fruit"
    elif has_stone_fruit:
        aroma = "Orchard Fruit"
    elif has_red_fruit and dominant_type == "Reds":
        aroma = "Red Cherry"
    elif has_tannic and dominant_type == "Reds":
        aroma = "Dark Berry"
    elif has_earth_spice:
        aroma = "Spicy & Herbal"
    else:
        first_term = top_aromas[0].get("term", "").title() if top_aromas else "Aromatic"
        aroma = first_term or "Aromatic"

    return f"{prefix} {aroma} {dominant_type}"



SOMMELIER_PALETTE: Tuple[str, ...] = (
    "#722F37",  # Cluster 0: Plum Ruby
    "#D9822B",  # Cluster 1: Toasted Amber
    "#C68B59",  # Cluster 2: Golden Oak
    "#B22222",  # Cluster 3: Vibrant Ruby
    "#E5C158",  # Cluster 4: Orchard Gold
    "#581845",  # Cluster 5: Spiced Cocoa Violet
    "#9C413D",  # Cluster 6: Terracotta Brick
    "#8FB339",  # Cluster 7: Lime-Straw Mineral
    "#4A0E17",  # Cluster 8: Deep Cassis Ruby
    "#8B1E3F",  # Cluster 9: Silky Crimson Rose
    "#6B2D5C",  # 10: Vintage Blend Violet / Black Fig
    "#70C1B3",  # 11: Coastal Saline / Oyster Shell Mineral
    "#F48B94",  # 12: Provencal Rosé / Fresh Wild Strawberry
    "#A0522D",  # 13: Earthy Nebbiolo / Dried Rose & Tobacco
    "#DDA0DD",  # 14: Viognier Lilac / White Floral Blossom
    "#800000",  # 15: Zinfandel Maroon / Bramble Jam
    "#DAA520",  # 16: Golden Semillon / Honeyed Wax
    "#483D8B",  # 17: Barossa Shiraz / Blueberry Pepper
    "#BC8F8F",  # 18: Blush Pinot Grigio / Honeydew & White Peach
    "#8B4513",  # 19: French Oak Cask / Dark Roasted Espresso
)


def compute_cluster_aroma_color(
    aromas: Sequence[str],
    dominant_variety: str = "",
    dominant_type: str = "",
    cluster_id: int = 0,
) -> str:
    """
    Computes sensory color reflecting the key stored aromas, dominant variety, and wine profile.
    Faithfully mirrors frontend/src/utils/aromaColors.ts.
    """
    clean_aromas = [str(a).lower().strip() for a in aromas if a]
    variety = str(dominant_variety).lower().strip()
    dom_type = str(dominant_type).lower().strip()

    if not clean_aromas:
        return SOMMELIER_PALETTE[abs(cluster_id) % len(SOMMELIER_PALETTE)]

    red_keywords = [
        "cabernet", "pinot noir", "merlot", "syrah", "shiraz", "sangiovese",
        "nebbiolo", "tempranillo", "malbec", "zinfandel", "grenache", "red blend",
        "bordeaux", "barbera", "gamay", "mourvedre", "carmenere", "tannat",
    ]
    white_keywords = [
        "chardonnay", "sauvignon blanc", "riesling", "pinot grigio", "pinot gris",
        "chenin blanc", "viognier", "gewurztraminer", "white blend", "gruner",
        "albarino", "glera", "semillon", "cortese", "trebbiano", "garganega",
    ]

    is_red_var = any(r in variety for r in red_keywords)
    is_white_var = any(w in variety for w in white_keywords)

    top1 = clean_aromas[0] if len(clean_aromas) > 0 else ""
    top2 = clean_aromas[1] if len(clean_aromas) > 1 else ""
    top12 = f"{top1} {top2}"

    citrus_mineral = sum(1 for a in clean_aromas if any(k in a for k in ["citrus", "lemon", "lime", "grapefruit", "mineral", "flint", "slate", "saline", "green apple"]))
    orchard = sum(1 for a in clean_aromas if any(k in a for k in ["apple", "peach", "pear", "melon", "apricot", "stone fruit", "nectarine"]))
    oak_vanilla = sum(1 for a in clean_aromas if any(k in a for k in ["vanilla", "toast", "brioche", "butter", "caramel", "oak", "cedar"]))
    earth_leather = sum(1 for a in clean_aromas if any(k in a for k in ["earth", "leather", "tobacco", "forest floor", "mushroom", "soil", "graphite", "cigar"]))
    spice = sum(1 for a in clean_aromas if any(k in a for k in ["spice", "pepper", "chocolate", "cocoa", "clove", "cinnamon", "anise"]))

    # 1. Crisp Citrus & Mineral Whites
    if (citrus_mineral >= 3 or any(k in top12 for k in ["citrus", "lemon", "lime", "mineral"])) and not is_red_var:
        return "#8FB339"

    # 2. Tree Fruit & Orchard Whites
    if (orchard >= 3 or any(k in top12 for k in ["apple", "peach", "pear", "melon"])) and not is_red_var and oak_vanilla < 2:
        return "#E5C158"

    # 3. Toasted Brioche & Vanilla Oak Whites
    if (oak_vanilla >= 2 or any(k in top12 for k in ["vanilla", "toast", "oak"])) and (is_white_var or "white" in dom_type or not is_red_var):
        if "toast" in top12 or "brioche" in top12:
            return "#D9822B"
        return "#C68B59"

    # 4. Deep Cassis & Midnight Blackberry
    if any(k in top12 for k in ["blackberry", "cassis", "black currant", "black fruit", "black"]):
        return "#4A0E17"

    # 5. Dark Plum & Velvet Bordeaux
    if "plum" in top12:
        return "#722F37"

    # 6. Fresh Red Berry / Raspberry / Strawberry
    if any(k in top12 for k in ["raspberry", "strawberry", "cranberry"]):
        return "#B22222"

    # 7. Earth, Leather, Tobacco & Toasted Oak
    if earth_leather >= 2 or any(any(k in a for k in ["earth", "leather", "tobacco"]) for a in clean_aromas[:6]):
        return "#9C413D"

    # 8. Dark Spiced Cocoa, Peppercorn & Cherry
    if (spice >= 2 or any(k in top12 for k in ["spice", "chocolate", "pepper"])) and any(any(k in a for k in ["blackberry", "chocolate", "dark", "plum"]) for a in clean_aromas):
        return "#581845"

    # 9. Silky Red Cherry & Delicate Herbs/Spice
    if "cherry" in top12 and any(any(k in a for k in ["herb", "spice", "berry"]) for a in clean_aromas):
        return "#8B1E3F"

    return SOMMELIER_PALETTE[abs(cluster_id) % len(SOMMELIER_PALETTE)]


# ---------------------------------------------------------------------------
# Configuration & Profile Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class ClusteringConfig:
    """Configuration options for dynamic macro clustering and evaluation."""
    k_min: int = K_MIN
    k_max: int = K_MAX
    batch_size: int = MINIBATCH_SIZE
    max_iter: int = MINIBATCH_MAX_ITER
    n_init: int = MINIBATCH_N_INIT
    random_state: int = CLUSTERING_RANDOM_STATE
    silhouette_sample_size: int = SILHOUETTE_SAMPLE_SIZE
    selection_strategy: str = "composite"  # 'composite', 'borda', 'elbow', 'ch_peak'
    weight_ch: float = 0.35
    weight_db: float = 0.35
    weight_sil: float = 0.30
    n_aroma_terms: int = 8
    min_cluster_size: int = PROD_MIN_CLUSTER_SIZE
    max_cluster_share: float = PROD_MAX_CLUSTER_SHARE


@dataclass
class ClusterProfile:
    """Full sommelier profile and descriptive statistics for a macro cluster."""
    id: int
    title: str
    count: int
    percentage: float
    avg_points: float
    median_points: float
    avg_price: float
    median_price: float
    dominant_variety: str
    dominant_type: str
    color: str = ""
    top_varieties: List[Dict[str, Any]] = field(default_factory=list)
    top_countries: List[Dict[str, Any]] = field(default_factory=list)
    top_aromas: List[Dict[str, Any]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 1. Dynamic k Evaluation & Metric Computation (k in [8, 16])
# ---------------------------------------------------------------------------

def evaluate_optimal_k(
    embeddings: np.ndarray,
    k_min: Optional[int] = None,
    k_max: Optional[int] = None,
    random_state: int = CLUSTERING_RANDOM_STATE,
    batch_size: int = MINIBATCH_SIZE,
    silhouette_sample_size: int = SILHOUETTE_SAMPLE_SIZE,
    config: Optional[ClusteringConfig] = None,
) -> Tuple[int, Dict[int, Dict[str, float]]]:
    """
    Evaluates MiniBatchKMeans clustering across candidate k in [k_min, k_max].
    Computes Calinski-Harabasz, Davies-Bouldin, and subsampled Silhouette scores across
    min(5000, N) samples.
    Selects optimal k maximizing the composite metric:
        Score(k) = 0.35 * z_ch + 0.35 * z_db + 0.30 * z_sil

    Args:
        embeddings: Feature embeddings array (N, D).
        k_min: Minimum candidate cluster count (default: 8).
        k_max: Maximum candidate cluster count (default: 16).
        random_state: Seed for deterministic evaluation.
        batch_size: Mini-batch sample size.
        silhouette_sample_size: Maximum samples for Silhouette metric (default: 5000).
        config: Optional ClusteringConfig override.

    Returns:
        optimal_k: Optimal cluster count strictly in [k_min, k_max].
        metrics_by_k: Mapping k -> dict containing CH, DB, Silhouette, Inertia, Composite.
    """
    if isinstance(k_min, ClusteringConfig):
        config = k_min
        k_min = None

    if config is not None:
        effective_k_min = k_min if k_min is not None else config.k_min
        effective_k_max = k_max if k_max is not None else config.k_max
        random_state = config.random_state
        batch_size = config.batch_size
        silhouette_sample_size = config.silhouette_sample_size
        w_ch = config.weight_ch
        w_db = config.weight_db
        w_sil = config.weight_sil
    else:
        effective_k_min = k_min if k_min is not None else K_MIN
        effective_k_max = k_max if k_max is not None else K_MAX
        w_ch = 0.35
        w_db = 0.35
        w_sil = 0.30

    X = embeddings.toarray() if issparse(embeddings) else np.asarray(embeddings, dtype=np.float32)
    N = X.shape[0]

    # Bound k_min and k_max to feasible sample counts
    effective_k_min = max(2, effective_k_min)
    effective_k_max = min(max(effective_k_min, effective_k_max), max(2, N - 1))
    actual_batch = min(batch_size, max(32, N))

    # Subsample for Silhouette score (min(5000, N))
    sil_sample_size = min(silhouette_sample_size, N)
    rng = np.random.RandomState(random_state)
    sub_indices = rng.choice(N, size=sil_sample_size, replace=False)
    X_sub = X[sub_indices]

    metrics_by_k: Dict[int, Dict[str, float]] = {}
    inertias: Dict[int, float] = {}

    for k in range(effective_k_min, effective_k_max + 1):
        mbk = MiniBatchKMeans(
            n_clusters=k,
            batch_size=actual_batch,
            n_init=MINIBATCH_N_INIT,
            max_iter=MINIBATCH_MAX_ITER,
            random_state=random_state,
            init="k-means++",
            reassignment_ratio=0.01,
        )
        labels = mbk.fit_predict(X)
        inertias[k] = float(mbk.inertia_)

        # Calinski-Harabasz: higher is better
        try:
            ch = float(calinski_harabasz_score(X, labels))
        except Exception:
            ch = 0.0

        # Davies-Bouldin: lower is better
        try:
            db = float(davies_bouldin_score(X, labels))
        except Exception:
            db = 10.0

        # Subsampled Silhouette: higher is better
        try:
            sub_labels = labels[sub_indices]
            if len(np.unique(sub_labels)) > 1:
                sil = float(silhouette_score(X_sub, sub_labels))
            else:
                sil = 0.0
        except Exception:
            sil = 0.0

        metrics_by_k[k] = {
            "calinski_harabasz": ch,
            "davies_bouldin": db,
            "silhouette": sil,
            "inertia": inertias[k],
        }

    # -----------------------------------------------------------------------
    # Composite Score Normalization: Score(k) = 0.35 * z_ch + 0.35 * z_db + 0.30 * z_sil
    # -----------------------------------------------------------------------
    k_values = sorted(metrics_by_k.keys())
    ch_vals = np.array([metrics_by_k[k]["calinski_harabasz"] for k in k_values])
    db_vals = np.array([metrics_by_k[k]["davies_bouldin"] for k in k_values])
    sil_vals = np.array([metrics_by_k[k]["silhouette"] for k in k_values])

    def min_max(arr: np.ndarray, invert: bool = False) -> np.ndarray:
        span = arr.max() - arr.min()
        if span == 0:
            return np.full_like(arr, 0.5)
        norm = (arr - arr.min()) / span
        return (1.0 - norm) if invert else norm

    z_ch = min_max(ch_vals, invert=False)
    z_db = min_max(db_vals, invert=True)   # Inverted: lower DB -> higher z_db
    z_sil = min_max(sil_vals, invert=False)

    composite_scores = w_ch * z_ch + w_db * z_db + w_sil * z_sil

    for idx, k in enumerate(k_values):
        metrics_by_k[k]["composite_score"] = float(composite_scores[idx])

    # Select optimal k maximizing composite score
    best_idx = int(np.argmax(composite_scores))
    optimal_k = k_values[best_idx]
    optimal_k = max(effective_k_min, min(effective_k_max, optimal_k))

    logger.info(
        "Dynamic k evaluation complete. Optimal k=%d (Composite Score: %.4f, CH: %.1f, DB: %.3f, Sil: %.3f)",
        optimal_k,
        metrics_by_k[optimal_k]["composite_score"],
        metrics_by_k[optimal_k]["calinski_harabasz"],
        metrics_by_k[optimal_k]["davies_bouldin"],
        metrics_by_k[optimal_k]["silhouette"],
    )

    return optimal_k, metrics_by_k


# ---------------------------------------------------------------------------
# 2. Cluster Viability Guardrails (R3 Requirement)
# ---------------------------------------------------------------------------

def validate_cluster_viability(
    labels: np.ndarray,
    min_size: int = PROD_MIN_CLUSTER_SIZE,
    max_share: float = PROD_MAX_CLUSTER_SHARE,
    sample_size: Optional[int] = None,
    raise_violations: bool = True,
) -> Union[bool, Tuple[bool, Dict[str, Any]]]:
    """
    Validates cluster viability guardrails:
    1. Minimum cluster population: no cluster has fewer than min_size wines.
    2. Maximum cluster share: no single cluster exceeds max_share of dataset.

    Dynamically scales min_size for small pilot / subsample runs (e.g. N=500 -> min_size=10).
    Raises AssertionError when guardrails are violated if raise_violations is True.

    Args:
        labels: 1D array of integer cluster assignments.
        min_size: Minimum wines per cluster in full production (default: 1000).
        max_share: Maximum allowable population percentage for any cluster (default: 0.60).
        sample_size: Optional total record count override.
        raise_violations: If True, raises AssertionError on violation.

    Returns:
        True if all clusters pass guardrails (or (is_viable, diagnostics) if raise_violations=False).
    """
    labels_arr = np.asarray(labels, dtype=np.int64)
    N = len(labels_arr) if sample_size is None else sample_size

    if N == 0:
        if raise_violations:
            raise AssertionError("Cluster size violation: Labels array is empty.")
        return False, {"is_viable": False, "violations": ["Labels array is empty."]}

    unique_clusters, counts = np.unique(labels_arr, return_counts=True)
    k = len(unique_clusters)

    # Dynamic scaling for pilot or unit test datasets (N < 2000)
    if N < 2000 and min_size >= 1000:
        effective_min_size = max(3, int(min_size * (N / RECORD_COUNT)))
    else:
        effective_min_size = min_size

    shares = counts / float(N)
    min_count = int(np.min(counts)) if len(counts) > 0 else 0
    max_count = int(np.max(counts)) if len(counts) > 0 else 0
    max_share_actual = float(np.max(shares)) if len(shares) > 0 else 0.0

    violations: List[str] = []
    if min_count < effective_min_size:
        violations.append(
            f"Cluster size violation: Smallest cluster has {min_count} wines (minimum viable threshold: {effective_min_size})."
        )
    if max_share_actual > max_share:
        violations.append(
            f"Mega-cluster violation: Largest cluster accounts for {max_share_actual:.2%} of wines (maximum viable cap: {max_share:.2%})."
        )

    is_viable = len(violations) == 0

    diagnostics = {
        "is_viable": is_viable,
        "total_records": N,
        "cluster_count": k,
        "min_cluster_size": min_count,
        "effective_min_size": effective_min_size,
        "max_cluster_size": max_count,
        "max_cluster_share": max_share_actual,
        "max_allowed_share": max_share,
        "counts": {int(c): int(cnt) for c, cnt in zip(unique_clusters, counts)},
        "shares": {int(c): float(sh) for c, sh in zip(unique_clusters, shares)},
        "violations": violations,
    }

    if not is_viable:
        logger.warning("Cluster viability check FAILED: %s", "; ".join(violations))
        if raise_violations:
            raise AssertionError("; ".join(violations))
    else:
        logger.info(
            "Cluster viability check PASSED: %d clusters, min_size=%d (>= %d), max_share=%.2f%% (<= %.2f%%)",
            k,
            min_count,
            effective_min_size,
            max_share_actual * 100.0,
            max_share * 100.0,
        )

    if raise_violations:
        return True
    return is_viable, diagnostics


def assert_cluster_viability(
    labels: np.ndarray,
    min_size: int = PROD_MIN_CLUSTER_SIZE,
    max_share: float = PROD_MAX_CLUSTER_SHARE,
) -> None:
    """Raises AssertionError if clustering solution fails viability guardrails."""
    validate_cluster_viability(labels, min_size=min_size, max_share=max_share, raise_violations=True)


# ---------------------------------------------------------------------------
# 3. Reviewer Independence Calculation (NMI < 0.12)
# ---------------------------------------------------------------------------

def compute_reviewer_nmi(
    cluster_ids: Sequence[int],
    critics: Sequence[Any],
) -> float:
    """
    Computes Normalized Mutual Information (NMI) between cluster assignments
    and critic (taster_name) identities, filtering out missing/NaN critics.

    Target Contract:
        NMI(Cluster, Taster) < 0.12 (eliminates Roger Voss / critic prose confounding).

    Args:
        cluster_ids: Sequence of cluster assignment integers.
        critics: Sequence of reviewer/taster names (may contain None, NaN, etc.).

    Returns:
        NMI score as float in [0.0, 1.0].
    """
    clusters = np.asarray(cluster_ids)
    tas = np.asarray(critics)

    # Filter out None, NaN, and empty strings
    valid_mask = []
    for val in tas:
        if val is None:
            valid_mask.append(False)
        elif isinstance(val, float) and np.isnan(val):
            valid_mask.append(False)
        elif str(val).strip().lower() in ("", "nan", "none"):
            valid_mask.append(False)
        else:
            valid_mask.append(True)
    mask = np.array(valid_mask, dtype=bool)

    if np.sum(mask) == 0:
        return 0.0

    return float(normalized_mutual_info_score(clusters[mask], tas[mask].astype(str)))


def compute_reviewer_ami(
    cluster_ids: Sequence[int],
    critics: Sequence[Any],
) -> float:
    """
    Computes Adjusted Mutual Information (AMI) between cluster assignments
    and critic (taster_name) identities, adjusting for finite-sample chance.

    On small subsamples (e.g., pilot N=500), raw NMI has expected finite-sample
    positive bias due to contingency table entropy. AMI provides chance-adjusted
    reviewer independence measurement (< 0.12).

    Args:
        cluster_ids: Sequence of cluster assignment integers.
        critics: Sequence of reviewer/taster names (may contain None, NaN, etc.).

    Returns:
        AMI score as float in [-1.0, 1.0].
    """
    clusters = np.asarray(cluster_ids)
    tas = np.asarray(critics)

    valid_mask = []
    for val in tas:
        if val is None:
            valid_mask.append(False)
        elif isinstance(val, float) and np.isnan(val):
            valid_mask.append(False)
        elif str(val).strip().lower() in ("", "nan", "none"):
            valid_mask.append(False)
        else:
            valid_mask.append(True)
    mask = np.array(valid_mask, dtype=bool)

    if np.sum(mask) == 0:
        return 0.0

    return float(adjusted_mutual_info_score(clusters[mask], tas[mask].astype(str)))


# ---------------------------------------------------------------------------
# 4. Fitting Macro Clusters
# ---------------------------------------------------------------------------

def fit_macro_clusters(
    embeddings: np.ndarray,
    k: int = DEFAULT_K_CLUSTERS,
    random_state: int = CLUSTERING_RANDOM_STATE,
    batch_size: int = MINIBATCH_SIZE,
    n_init: int = MINIBATCH_N_INIT,
    max_iter: int = MINIBATCH_MAX_ITER,
    return_model: bool = False,
    config: Optional[ClusteringConfig] = None,
) -> Union[np.ndarray, Tuple[np.ndarray, MiniBatchKMeans]]:
    """
    Fits MiniBatchKMeans with k clusters and returns cluster labels.

    Args:
        embeddings: Feature embeddings array (N, D).
        k: Cluster count (defaults to 14).
        random_state: Seed for reproducible initialization.
        batch_size: Mini-batch sample size.
        n_init: Distinct initializations.
        max_iter: Maximum EM iterations.
        return_model: If True, returns (labels, model) tuple; if False, returns labels only.
        config: Optional ClusteringConfig override.

    Returns:
        labels: np.ndarray of shape (N,) typed as np.uint16 with values in [0, k-1].
        (Optional) model: Fitted MiniBatchKMeans instance if return_model is True.
    """
    if config is not None:
        random_state = config.random_state
        batch_size = config.batch_size
        n_init = config.n_init
        max_iter = config.max_iter

    X = embeddings.toarray() if issparse(embeddings) else np.asarray(embeddings, dtype=np.float32)
    N = X.shape[0]
    actual_batch = min(batch_size, max(32, N))

    kmeans = MiniBatchKMeans(
        n_clusters=k,
        batch_size=actual_batch,
        n_init=n_init,
        max_iter=max_iter,
        random_state=random_state,
        init="k-means++",
        reassignment_ratio=0.01,
    )
    labels = kmeans.fit_predict(X).astype(np.uint16)

    if return_model:
        return labels, kmeans
    return labels


# ---------------------------------------------------------------------------
# 5. Sensory-Only Sommelier Title Synthesis (R3 Requirement)
# ---------------------------------------------------------------------------

def synthesize_sommelier_titles(
    df: pd.DataFrame,
    labels: np.ndarray,
    profiles: Optional[Union[List[Dict[str, Any]], np.ndarray]] = None,
    cluster_centers: Optional[np.ndarray] = None,
    cluster_aromas: Optional[Dict[int, List[Dict[str, Any]]]] = None,
    verified_profiles: Optional[List[Dict[str, Any]]] = None,
) -> Dict[int, str]:
    """
    Synthesizes pure sensory tasting titles for each cluster from centroid statistics.
    Strictly eliminates generic categorization prefixes ('Bold', 'Opulent', 'Classic', 'Structured Red')
    and category suffixes ('Reds', 'Whites').

    Contract Format:
        "[Primary Aromas] & [Palate/Structure]"
        e.g., "Dark Fruit, Wet Earth & Grippy Tannins"
              "Crisp Citrus, Green Apple & Bright Acidity"
              "Ripe Stone Fruit, Vanilla & Toasted Oak"

    Args:
        df: Pipeline DataFrame containing wine descriptions, varieties, etc.
        labels: Array of cluster label assignments for each row.
        profiles: Polymorphic argument: either list of verified profile dicts or cluster centers array.
        cluster_centers: Optional centroid coordinates array (k, D).
        cluster_aromas: Precomputed aroma lists per cluster from TF-IDF.
        verified_profiles: Optional list of verified distillation profile dicts.

    Returns:
        title_map: Dict mapping cluster ID -> unique sensory sommelier title.
    """
    # Disambiguate polymorphic profiles argument
    if profiles is not None:
        if isinstance(profiles, list):
            verified_profiles = profiles
        elif isinstance(profiles, np.ndarray):
            cluster_centers = profiles

    df_work = df.copy()
    df_work["cluster_id"] = labels
    unique_clusters = sorted(df_work["cluster_id"].unique())

    title_map: Dict[int, str] = {}
    used_titles: Set[str] = set()

    for c in unique_clusters:
        c_mask = df_work["cluster_id"] == c
        c_df = df_work[c_mask]
        indices = np.where(c_mask)[0]

        top_aromas: List[str] = []
        palate_clause = "Balanced Structure"

        # Path A: Using verified LLM profiles if provided
        if verified_profiles is not None and len(verified_profiles) == len(df_work):
            aroma_counts: Dict[str, int] = {}
            tannin_counts: Dict[str, int] = {}
            acidity_counts: Dict[str, int] = {}
            body_counts: Dict[str, int] = {}
            oak_counts: Dict[str, int] = {}

            for idx in indices:
                p = verified_profiles[idx]
                if isinstance(p, dict):
                    for a in p.get("aromas", []):
                        a_clean = str(a).strip().title()
                        if a_clean and a_clean.lower() not in WINE_DOMAIN_STOPWORDS:
                            aroma_counts[a_clean] = aroma_counts.get(a_clean, 0) + 1
                    def _safe_str(val: Any) -> str:
                        if isinstance(val, dict):
                            val = val.get("value", val.get("level", "not_mentioned"))
                        if val is None or not isinstance(val, (str, int, float)):
                            return "not_mentioned"
                        s = str(val).lower().strip()
                        return s if s else "not_mentioned"

                    t = _safe_str(p.get("tannins"))
                    if t != "not_mentioned":
                        tannin_counts[t] = tannin_counts.get(t, 0) + 1
                    ac = _safe_str(p.get("acidity"))
                    if ac != "not_mentioned":
                        acidity_counts[ac] = acidity_counts.get(ac, 0) + 1
                    b = _safe_str(p.get("body"))
                    if b != "not_mentioned":
                        body_counts[b] = body_counts.get(b, 0) + 1
                    o = _safe_str(p.get("oak"))
                    if o != "not_mentioned":
                        oak_counts[o] = oak_counts.get(o, 0) + 1

            sorted_aromas = sorted(aroma_counts.items(), key=lambda x: x[1], reverse=True)
            top_aromas = [a[0] for a in sorted_aromas[:2]]

            dom_tannins = max(tannin_counts, key=tannin_counts.get) if tannin_counts else "not_mentioned"
            dom_acidity = max(acidity_counts, key=acidity_counts.get) if acidity_counts else "not_mentioned"
            dom_body = max(body_counts, key=body_counts.get) if body_counts else "not_mentioned"
            has_oak = oak_counts.get("present", 0) > oak_counts.get("absent", 0)

            if dom_tannins == "high" and has_oak:
                palate_clause = "Grippy Tannins & Oak"
            elif dom_tannins == "high":
                palate_clause = "Grippy Tannins"
            elif dom_acidity == "high":
                palate_clause = "Bright Acidity"
            elif has_oak:
                palate_clause = "Toasted Oak"
            elif dom_body == "full":
                palate_clause = "Full Body"
            elif dom_acidity == "medium":
                palate_clause = "Balanced Acidity"
            else:
                palate_clause = "Balanced Structure"

        # Path B: Fallback to text inspection if no verified profiles or top_aromas empty
        if not top_aromas:
            if cluster_aromas is not None and int(c) in cluster_aromas:
                raw_items = cluster_aromas[int(c)]
                for it in raw_items:
                    t = str(it.get("term", "") if isinstance(it, dict) else it).strip().title()
                    if t and t.lower() not in WINE_DOMAIN_STOPWORDS and len(t) > 2:
                        if t not in top_aromas:
                            top_aromas.append(t)
                    if len(top_aromas) >= 2:
                        break

            if not top_aromas:
                desc_text = " ".join(c_df["description"].dropna().astype(str).tolist()).lower()
                for cand in ["Blackberry", "Dark Plum", "Cherry", "Citrus", "Green Apple", "Stone Fruit", "Pear", "Cassis"]:
                    if cand.lower() in desc_text and cand not in top_aromas:
                        top_aromas.append(cand)
                    if len(top_aromas) >= 2:
                        break

            if not top_aromas:
                top_aromas = ["Subtle Fruit", "Delicate Floral"]
            elif len(top_aromas) == 1:
                top_aromas.append("Minerality")

            # Check palate keywords in text
            desc_text = " ".join(c_df["description"].dropna().astype(str).tolist()).lower()
            if "tannin" in desc_text and "oak" in desc_text:
                palate_clause = "Grippy Tannins & Oak"
            elif "tannin" in desc_text or "firm" in desc_text or "grippy" in desc_text:
                palate_clause = "Grippy Tannins"
            elif "acidity" in desc_text or "crisp" in desc_text or "bright" in desc_text:
                palate_clause = "Bright Acidity"
            elif "oak" in desc_text or "vanilla" in desc_text:
                palate_clause = "Toasted Oak"
            elif "full-bodied" in desc_text or "rich" in desc_text:
                palate_clause = "Full Body"
            else:
                palate_clause = "Balanced Structure"

        aroma_clause = ", ".join(top_aromas)
        candidate_title = f"{aroma_clause} & {palate_clause}"

        # Disambiguate if collision
        if candidate_title in used_titles:
            dominant_variety = "Unknown"
            if "variety" in c_df.columns:
                vc = c_df["variety"].value_counts()
                if not vc.empty:
                    dominant_variety = str(vc.index[0])
            candidate_title = f"{candidate_title} ({dominant_variety})"
        if candidate_title in used_titles:
            candidate_title = f"Cluster {c}: {candidate_title}"

        used_titles.add(candidate_title)
        title_map[int(c)] = candidate_title

    return title_map


# ---------------------------------------------------------------------------
# 6. TF-IDF Aroma Extraction & Cluster Profiling
# ---------------------------------------------------------------------------

def extract_cluster_aromas(
    descriptions: Union[pd.Series, List[str]],
    labels: np.ndarray,
    top_n: int = 8,
    aroma_lexicon: Optional[Set[str]] = None,
) -> Dict[int, List[Dict[str, Any]]]:
    """Extracts top distinguishing sommelier aroma terms per cluster via cluster-level TF-IDF."""
    df_temp = pd.DataFrame({"desc": descriptions, "cluster": labels})
    df_temp["desc"] = df_temp["desc"].fillna("")

    unique_clusters = sorted(df_temp["cluster"].unique())
    cluster_docs = [
        " ".join(df_temp.loc[df_temp["cluster"] == c, "desc"])
        for c in unique_clusters
    ]

    stop_words = list(TfidfVectorizer(stop_words="english").get_stop_words()) + list(WINE_DOMAIN_STOPWORDS)

    vectorizer = TfidfVectorizer(
        max_features=3000,
        stop_words=stop_words,
        ngram_range=(1, 2),
        max_df=1.0,
        min_df=1,
    )

    tfidf_matrix = vectorizer.fit_transform(cluster_docs)
    vocab = np.array(vectorizer.get_feature_names_out())

    cluster_aromas: Dict[int, List[Dict[str, Any]]] = {}
    for idx, c in enumerate(unique_clusters):
        row = tfidf_matrix.getrow(idx).toarray().flatten()
        top_indices = row.argsort()[::-1]

        terms: List[Dict[str, Any]] = []
        for term_idx in top_indices:
            term = str(vocab[term_idx])
            weight = float(row[term_idx])
            if weight <= 0:
                break
            if aroma_lexicon and term.lower() not in aroma_lexicon:
                continue
            terms.append({"term": term, "tfidf_score": round(weight, 4)})
            if len(terms) >= top_n:
                break

        # Fallback if filtered too strictly
        if len(terms) < 3:
            for term_idx in top_indices[:top_n]:
                term = str(vocab[term_idx])
                if not any(t["term"] == term for t in terms):
                    terms.append({"term": term, "tfidf_score": round(float(row[term_idx]), 4)})

        cluster_aromas[int(c)] = terms[:top_n]

    return cluster_aromas


def auto_label_clusters(
    descriptions: Union[List[str], pd.Series],
    cluster_labels: np.ndarray,
    k: Optional[int] = None,
    top_n: int = 4,
) -> Dict[int, Dict[str, Any]]:
    """
    Computes TF-IDF per cluster across aggregated texts to find top distinctive terms.
    Generates sensory cluster profiles.
    """
    desc_list = [d if isinstance(d, str) else "" for d in descriptions]
    if k is None:
        unique_k = np.unique(cluster_labels)
        k = int(unique_k.max() + 1) if len(unique_k) > 0 else 1

    cluster_aromas = extract_cluster_aromas(desc_list, cluster_labels, top_n=top_n)

    dummy_df = pd.DataFrame({"description": desc_list})
    titles = synthesize_sommelier_titles(dummy_df, cluster_labels, cluster_aromas=cluster_aromas)

    cluster_profiles: Dict[int, Dict[str, Any]] = {}
    for c in range(k):
        top_items = cluster_aromas.get(c, [])
        clean_terms = [item["term"] for item in top_items]
        count = int(np.sum(cluster_labels == c))
        title = titles.get(c, f"Cluster {c}")
        cluster_profiles[c] = {
            "id": c,
            "name": title,
            "title": title,
            "aromas_top": clean_terms,
            "count": count,
        }

    return cluster_profiles


def generate_cluster_profiles(
    df: pd.DataFrame,
    labels: np.ndarray,
    cluster_aromas: Dict[int, List[Dict[str, Any]]],
    cluster_centers: Optional[np.ndarray] = None,
) -> List[ClusterProfile]:
    """Computes centroid descriptive statistics and compiles cluster profiles with sensory titles."""
    df_work = df.copy()
    df_work["cluster"] = labels
    total_records = len(df_work)
    unique_clusters = sorted(df_work["cluster"].unique())

    # Generate pure sensory sommelier titles
    title_map = synthesize_sommelier_titles(
        df_work,
        labels,
        cluster_centers=cluster_centers,
        cluster_aromas=cluster_aromas,
    )

    profiles: List[ClusterProfile] = []

    for c in unique_clusters:
        c_df = df_work[df_work["cluster"] == c]
        count = len(c_df)
        pct = round((count / total_records) * 100, 2) if total_records > 0 else 0.0

        avg_pts = round(float(c_df["points"].mean()), 2) if "points" in c_df.columns else 88.0
        med_pts = round(float(c_df["points"].median()), 1) if "points" in c_df.columns else 88.0
        avg_prc = round(float(c_df["price"].mean()), 2) if "price" in c_df.columns else 25.0
        med_prc = round(float(c_df["price"].median()), 2) if "price" in c_df.columns else 25.0

        # Top 5 varieties
        top_vars: List[Dict[str, Any]] = []
        dominant_variety = "Unknown"
        if "variety" in c_df.columns:
            var_counts = c_df["variety"].value_counts().head(5)
            top_vars = [
                {"variety": str(v), "count": int(cnt), "percentage": round((cnt / count) * 100, 2)}
                for v, cnt in var_counts.items()
            ]
            dominant_variety = top_vars[0]["variety"] if top_vars else "Unknown"

        # Top 3 countries
        top_countries: List[Dict[str, Any]] = []
        if "country" in c_df.columns:
            country_counts = c_df["country"].value_counts().head(3)
            top_countries = [
                {"country": str(k_val), "count": int(cnt), "percentage": round((cnt / count) * 100, 2)}
                for k_val, cnt in country_counts.items()
            ]

        dominant_type = "Sensory Cluster"
        aromas = cluster_aromas.get(int(c), [])
        title = title_map.get(int(c), f"Cluster {c}")
        clean_aroma_terms = [a.get("term", "") if isinstance(a, dict) else str(a) for a in aromas]
        color = compute_cluster_aroma_color(
            clean_aroma_terms,
            dominant_variety=dominant_variety,
            dominant_type=dominant_type,
            cluster_id=int(c),
        )

        profiles.append(ClusterProfile(
            id=int(c),
            title=title,
            count=count,
            percentage=pct,
            avg_points=avg_pts,
            median_points=med_pts,
            avg_price=avg_prc,
            median_price=med_prc,
            dominant_variety=dominant_variety,
            dominant_type=dominant_type,
            color=color,
            top_varieties=top_vars,
            top_countries=top_countries,
            top_aromas=aromas,
        ))

    return profiles


def generate_sensory_cluster_profiles(
    df: pd.DataFrame,
    labels: np.ndarray,
    verified_profiles: List[Dict[str, Any]],
) -> List[ClusterProfile]:
    """Computes cluster profiles using verified LLM sensory distillation profiles."""
    df_work = df.copy()
    df_work["cluster"] = labels
    total_records = len(df_work)
    unique_clusters = sorted(df_work["cluster"].unique())

    title_map = synthesize_sommelier_titles(df_work, labels, verified_profiles=verified_profiles)
    profiles: List[ClusterProfile] = []

    for c in unique_clusters:
        c_mask = df_work["cluster"] == c
        c_df = df_work[c_mask]
        indices = np.where(c_mask)[0]
        count = len(c_df)
        pct = round((count / total_records) * 100, 2) if total_records > 0 else 0.0

        avg_pts = round(float(c_df["points"].mean()), 2) if "points" in c_df.columns else 88.0
        med_pts = round(float(c_df["points"].median()), 1) if "points" in c_df.columns else 88.0
        avg_prc = round(float(c_df["price"].mean()), 2) if "price" in c_df.columns else 25.0
        med_prc = round(float(c_df["price"].median()), 2) if "price" in c_df.columns else 25.0

        # Top 5 varieties
        top_vars: List[Dict[str, Any]] = []
        dominant_variety = "Unknown"
        if "variety" in c_df.columns:
            var_counts = c_df["variety"].value_counts().head(5)
            top_vars = [
                {"variety": str(v), "count": int(cnt), "percentage": round((cnt / count) * 100, 2)}
                for v, cnt in var_counts.items()
            ]
            dominant_variety = top_vars[0]["variety"] if top_vars else "Unknown"

        # Top 3 countries
        top_countries: List[Dict[str, Any]] = []
        if "country" in c_df.columns:
            country_counts = c_df["country"].value_counts().head(3)
            top_countries = [
                {"country": str(k_val), "count": int(cnt), "percentage": round((cnt / count) * 100, 2)}
                for k_val, cnt in country_counts.items()
            ]

        # Top verified aromas
        aroma_counts: Dict[str, int] = {}
        for idx in indices:
            p = verified_profiles[idx]
            if isinstance(p, dict):
                for a in p.get("aromas", []):
                    a_clean = str(a).strip().title()
                    if a_clean and a_clean.lower() not in WINE_DOMAIN_STOPWORDS:
                        aroma_counts[a_clean] = aroma_counts.get(a_clean, 0) + 1

        sorted_aromas = sorted(aroma_counts.items(), key=lambda x: x[1], reverse=True)[:8]
        top_aromas = [{"term": a[0], "count": a[1]} for a in sorted_aromas]

        title = title_map.get(int(c), f"Cluster {c}")
        clean_aroma_terms = [a["term"] for a in top_aromas]
        color = compute_cluster_aroma_color(
            clean_aroma_terms,
            dominant_variety=dominant_variety,
            dominant_type="Sensory Cluster",
            cluster_id=int(c),
        )

        profiles.append(ClusterProfile(
            id=int(c),
            title=title,
            count=count,
            percentage=pct,
            avg_points=avg_pts,
            median_points=med_pts,
            avg_price=avg_prc,
            median_price=med_prc,
            dominant_variety=dominant_variety,
            dominant_type="Sensory Cluster",
            color=color,
            top_varieties=top_vars,
            top_countries=top_countries,
            top_aromas=top_aromas,
        ))

    return profiles


def run_macro_clustering(
    df: pd.DataFrame,
    feature_matrix: Optional[np.ndarray] = None,
    config: Optional[ClusteringConfig] = None,
    aroma_lexicon: Optional[Set[str]] = None,
) -> Tuple[pd.DataFrame, List[ClusterProfile], Dict[int, Dict[str, float]]]:
    """
    End-to-end execution of macro clustering:
    1. Prepares dense feature matrix
    2. Dynamically evaluates optimal k in [8, 16] and fits MiniBatchKMeans
    3. Validates cluster viability guardrails (>= 1,000 wines, <= 60% share)
    4. Extracts TF-IDF aroma signatures per cluster
    5. Generates sensory-only sommelier titles & centroid statistics
    6. Appends cluster_id and cluster_label columns to df.
    """
    if config is None:
        config = ClusteringConfig()

    logger.info("Starting global macro clustering on %d records...", len(df))

    if feature_matrix is None:
        logger.info("Computing fallback TF-IDF + TruncatedSVD feature matrix...")
        tfidf = TfidfVectorizer(max_features=2500, stop_words="english", min_df=1, ngram_range=(1, 2))
        X_sp = tfidf.fit_transform(df["description"].fillna(""))
        n_features = X_sp.shape[1]
        if n_features <= 64:
            feature_matrix = X_sp.toarray().astype(np.float32)
        else:
            n_comp = min(64, n_features - 1)
            svd = TruncatedSVD(n_components=n_comp, random_state=config.random_state)
            feature_matrix = svd.fit_transform(X_sp).astype(np.float32)

    # Step 1: Dynamic k evaluation in [8, 16] and cluster fitting
    optimal_k, metrics_by_k = evaluate_optimal_k(feature_matrix, config=config)
    labels, kmeans_model = fit_macro_clusters(
        feature_matrix, k=optimal_k, return_model=True, config=config
    )

    # Step 2: Validate viability guardrails (non-fatal warning during general run)
    validate_cluster_viability(
        labels,
        min_size=config.min_cluster_size,
        max_share=config.max_cluster_share,
        raise_violations=False,
    )

    # Step 3: TF-IDF aroma signatures
    cluster_aromas = extract_cluster_aromas(
        df["description"], labels, top_n=config.n_aroma_terms, aroma_lexicon=aroma_lexicon
    )

    # Step 4: Cluster profiles with sensory-only titles
    profiles = generate_cluster_profiles(
        df,
        labels,
        cluster_aromas,
        cluster_centers=kmeans_model.cluster_centers_,
    )
    title_map = {p.id: p.title for p in profiles}

    # Step 5: Enrich DataFrame
    df_out = df.copy()
    df_out["cluster_id"] = labels
    df_out["cluster_label"] = df_out["cluster_id"].map(title_map)

    return df_out, profiles, metrics_by_k
