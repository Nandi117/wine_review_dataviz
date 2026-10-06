"""
data_pipeline/clustering.py

Dynamic Macro Clustering (k in [8, 20]) and TF-IDF Sommelier Auto-Labeling.
Fulfills Milestone 1 Features 3 & 4:
- Dynamic k evaluation using MiniBatchKMeans across k in [8, 20]
- Multi-criteria validation: Calinski-Harabasz, Davies-Bouldin, and subsampled Silhouette metrics
- Deterministic random seeding and Kneedle elbow analysis
- Macro cluster assignment to contiguous little-endian uint16 IDs
- Cluster-level TF-IDF aroma profiling and sommelier title synthesis
- Centroid descriptive statistics computation for companion metadata
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple, Union

import numpy as np
import pandas as pd
from scipy.sparse import issparse
from sklearn.cluster import MiniBatchKMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    calinski_harabasz_score,
    davies_bouldin_score,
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
    SILHOUETTE_SAMPLE_SIZE,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Stopwords and Varietal Lexicons
# ---------------------------------------------------------------------------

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
    top_varieties: List[Dict[str, Any]] = field(default_factory=list)
    top_countries: List[Dict[str, Any]] = field(default_factory=list)
    top_aromas: List[Dict[str, Any]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 1. Dynamic k Evaluation & Metric Computation
# ---------------------------------------------------------------------------

def evaluate_optimal_k(
    embeddings: np.ndarray,
    k_min: int = K_MIN,
    k_max: int = K_MAX,
    random_state: int = CLUSTERING_RANDOM_STATE,
    batch_size: int = MINIBATCH_SIZE,
    silhouette_sample_size: int = SILHOUETTE_SAMPLE_SIZE,
    config: Optional[ClusteringConfig] = None,
) -> Tuple[int, Dict[int, Dict[str, float]]]:
    """
    Evaluates MiniBatchKMeans clustering across k in [k_min, k_max].
    Calculates Calinski-Harabasz, Davies-Bouldin, and subsampled Silhouette scores.

    Supports both positional parameter calls and ClusteringConfig injection.

    Returns:
        optimal_k: The selected optimal number of clusters (strictly in [k_min, k_max]).
        metrics_by_k: Dictionary mapping k to metric scores dict.
    """
    # Polymorphic config support
    if isinstance(k_min, ClusteringConfig):
        config = k_min
        k_min = config.k_min
        k_max = config.k_max
        random_state = config.random_state
        batch_size = config.batch_size
        silhouette_sample_size = config.silhouette_sample_size
    elif config is not None:
        k_min = config.k_min
        k_max = config.k_max
        random_state = config.random_state
        batch_size = config.batch_size
        silhouette_sample_size = config.silhouette_sample_size

    # Ensure dense representation for metrics (CH and DB require dense array-like)
    X = embeddings.toarray() if issparse(embeddings) else np.asarray(embeddings, dtype=np.float32)
    N = X.shape[0]

    # Validate bounds
    k_min = max(2, k_min)
    k_max = min(max(k_min, k_max), max(2, N - 1))
    actual_batch = min(batch_size, max(32, N))

    # Deterministic subsample for fast silhouette calculation
    sil_sample_size = min(silhouette_sample_size, N)
    rng = np.random.RandomState(random_state)
    sub_indices = rng.choice(N, size=sil_sample_size, replace=False)
    X_sub = X[sub_indices]

    metrics_by_k: Dict[int, Dict[str, float]] = {}
    inertias: Dict[int, float] = {}

    for k in range(k_min, k_max + 1):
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
    # Multi-Criteria Scoring (Composite Normalization)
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
    z_db = min_max(db_vals, invert=True)  # Lower DB is better
    z_sil = min_max(sil_vals, invert=False)

    w_ch = config.weight_ch if config else 0.35
    w_db = config.weight_db if config else 0.35
    w_sil = config.weight_sil if config else 0.30

    composite_scores = w_ch * z_ch + w_db * z_db + w_sil * z_sil

    for idx, k in enumerate(k_values):
        metrics_by_k[k]["composite_score"] = float(composite_scores[idx])

    # Selection
    strategy = config.selection_strategy if config else "composite"
    if strategy == "ch_peak":
        best_idx = int(np.argmax(ch_vals))
    elif strategy == "elbow" and len(k_values) >= 3:
        i_min, i_max = inertias[k_min], inertias[k_max]
        distances = []
        for k in k_values:
            dist = abs((i_max - i_min) * k - (k_max - k_min) * inertias[k] + k_max * i_min - k_min * i_max)
            distances.append(dist)
        best_idx = int(np.argmax(distances))
    else:  # Default: composite
        best_idx = int(np.argmax(composite_scores))

    optimal_k = k_values[best_idx]
    optimal_k = max(k_min, min(k_max, optimal_k))
    return optimal_k, metrics_by_k


# ---------------------------------------------------------------------------
# 2. Cluster Fitting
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
# 3. TF-IDF Aroma Profiling & Title Synthesis
# ---------------------------------------------------------------------------

def auto_label_clusters(
    descriptions: Union[List[str], pd.Series],
    cluster_labels: np.ndarray,
    k: Optional[int] = None,
    top_n: int = 4,
) -> Dict[int, Dict[str, Any]]:
    """
    Computes TF-IDF per cluster across aggregated texts to find top distinctive terms.
    Generates cluster metadata matching contract specifications.

    Args:
        descriptions: List or Series of wine review descriptions.
        cluster_labels: Array of cluster IDs in [0, k-1].
        k: Number of clusters (inferred from unique labels if None).
        top_n: Number of distinctive aroma terms to extract.

    Returns:
        Dictionary mapping cluster ID to profile metadata dict.
    """
    desc_list = [d if isinstance(d, str) else "" for d in descriptions]
    if k is None:
        unique_k = np.unique(cluster_labels)
        k = int(unique_k.max() + 1) if len(unique_k) > 0 else 1

    # Concatenate texts per cluster into a single document
    cluster_docs: List[str] = []
    counts_per_cluster: Dict[int, int] = {}

    for c in range(k):
        docs_c = [desc_list[i] for i in range(len(desc_list)) if cluster_labels[i] == c]
        cluster_docs.append(" ".join(docs_c) if docs_c else "wine")
        counts_per_cluster[c] = len(docs_c)

    # Base english stop words + domain specific words
    stop_words = list(TfidfVectorizer(stop_words="english").get_stop_words()) + list(WINE_DOMAIN_STOPWORDS)

    vectorizer = TfidfVectorizer(
        max_features=1500,
        stop_words=stop_words,
        ngram_range=(1, 2),
        max_df=1.0,
        min_df=1,
    )

    tfidf_matrix = vectorizer.fit_transform(cluster_docs)
    feature_names = np.array(vectorizer.get_feature_names_out())

    cluster_profiles: Dict[int, Dict[str, Any]] = {}
    for c in range(k):
        row = tfidf_matrix.getrow(c).toarray().flatten()
        top_indices = row.argsort()[::-1][:top_n]
        top_terms = feature_names[top_indices].tolist() if len(top_indices) > 0 else ["wine"]

        # Ensure top terms are clean
        clean_terms = [t for t in top_terms if len(t.strip()) > 0]
        if not clean_terms:
            clean_terms = ["balanced", "fruit"]

        name = f"Cluster {c}: {', '.join(clean_terms[:2]).title()}"
        cluster_profiles[c] = {
            "id": c,
            "name": name,
            "title": name,
            "aromas_top": clean_terms,
            "count": int(counts_per_cluster[c]),
        }

    return cluster_profiles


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
    """Synthesizes human-readable sommelier cluster title."""
    terms_str = " ".join([a.get("term", "") for a in top_aromas]).lower()

    has_oak = any(t in terms_str for t in ["oak", "wood", "vanilla", "cedar", "toast", "tobacco", "cigar"])
    has_tannic = any(t in terms_str for t in ["tannin", "firm", "structure", "cassis", "dark fruit", "blackberry"])
    has_citrus = any(t in terms_str for t in ["citrus", "lemon", "lime", "grapefruit", "tangerine"])
    has_crisp = any(t in terms_str for t in ["crisp", "acidity", "fresh", "green apple", "bright", "mineral"])
    has_tropical = any(t in terms_str for t in ["tropical", "pineapple", "mango", "guava", "melon"])
    has_stone_fruit = any(t in terms_str for t in ["peach", "pear", "nectarine", "apricot", "apple"])
    has_red_fruit = any(t in terms_str for t in ["cherry", "red fruit", "raspberry", "strawberry", "cranberry"])
    has_earth_spice = any(t in terms_str for t in ["earth", "underbrush", "spice", "clove", "pepper", "herb"])

    # Prefix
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

    # Aroma descriptor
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


def generate_cluster_profiles(
    df: pd.DataFrame,
    labels: np.ndarray,
    cluster_aromas: Dict[int, List[Dict[str, Any]]],
) -> List[ClusterProfile]:
    """Computes centroid descriptive statistics and compiles cluster profiles."""
    df_work = df.copy()
    df_work["cluster"] = labels
    total_records = len(df_work)
    unique_clusters = sorted(df_work["cluster"].unique())

    profiles: List[ClusterProfile] = []
    generated_titles: Set[str] = set()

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
                {"country": str(k), "count": int(cnt), "percentage": round((cnt / count) * 100, 2)}
                for k, cnt in country_counts.items()
            ]

        dominant_type = classify_wine_category(c_df["variety"]) if "variety" in c_df.columns else "Blends"
        aromas = cluster_aromas.get(int(c), [])

        title = synthesize_cluster_title(dominant_type, aromas, dominant_variety, avg_pts, avg_prc)
        if title in generated_titles:
            title = f"{title} ({dominant_variety})"
        generated_titles.add(title)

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
            top_varieties=top_vars,
            top_countries=top_countries,
            top_aromas=aromas,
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
    1. Prepares dense feature matrix (SVD fallback if feature_matrix is None)
    2. Dynamically evaluates optimal k and fits MiniBatchKMeans
    3. Extracts TF-IDF aroma signatures per cluster
    4. Generates unique sommelier titles & centroid statistics
    5. Appends cluster_id and cluster_label columns to df.
    """
    if config is None:
        config = ClusteringConfig()

    logger.info("Starting macro clustering on %d records...", len(df))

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

    # Step 1: Dynamic k evaluation and cluster fitting
    optimal_k, metrics_by_k = evaluate_optimal_k(feature_matrix, config=config)
    labels = fit_macro_clusters(feature_matrix, k=optimal_k, config=config)

    # Step 2: TF-IDF aroma signatures
    cluster_aromas = extract_cluster_aromas(
        df["description"], labels, top_n=config.n_aroma_terms, aroma_lexicon=aroma_lexicon
    )

    # Step 3: Cluster profiles
    profiles = generate_cluster_profiles(df, labels, cluster_aromas)
    title_map = {p.id: p.title for p in profiles}

    # Step 4: Enrich DataFrame
    df_out = df.copy()
    df_out["cluster_id"] = labels
    df_out["cluster_label"] = df_out["cluster_id"].map(title_map)

    return df_out, profiles, metrics_by_k
