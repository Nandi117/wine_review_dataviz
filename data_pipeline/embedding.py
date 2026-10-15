"""
data_pipeline/embedding.py

Feature 5 & R2: Canonical Projection & Bi-Encoder Embeddings (384D).
Combines Grounded LLM sensory extractions into standardized prompt strings,
eliminates reviewer stylometrics (e.g., Roger Voss / Virginie Boone syntax templates),
and produces dense 384D L2-normalized float32 vectors.

Guarantees:
- Canonical prompt string adheres strictly to:
    "Varietal: {variety}. Aromas: {aromas_str}. Palate: {structure_str}."
    (or varietal baseline for ~7.8% non-evaluative reviews:
    "Wine style: {variety}. Profile: balanced everyday wine with neutral fruit.")
- Output shape is strictly (N, 384) float32.
- All vectors are L2-normalized: ||E_i|| == 1.0 (unit cosine hypersphere).
- Robust fallbacks: TF-IDF + Sommelier Aroma Lexicon + TruncatedSVD fallback if SentenceTransformer unavailable.
- Defensive guards: Handles polymorphic profiles, None aroma keys, None palate keys, zero-norm rows.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence, Union

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

from data_pipeline.config import CLUSTERING_RANDOM_STATE

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_DIM = 384
DEFAULT_MAX_FEATURES = 3000
DEFAULT_AROMA_WEIGHT = 2.0
DEFAULT_MODEL_NAME = "BAAI/bge-small-en-v1.5"

# Process-level model cache to prevent redundant weight re-loading
_MODEL_CACHE: Dict[str, Any] = {}


# ---------------------------------------------------------------------------
# 1. Canonical Sensory String Builder (R2 Requirement)
# ---------------------------------------------------------------------------

def build_canonical_sensory_string(
    variety: str,
    profile: Union[Dict[str, Any], Any],
    include_variety: bool = False,
) -> str:
    """
    Transforms structured sensory extraction facts into a standardized prompt string,
    completely eliminating critic stylometrics, syntax templates, and reviewer bias.

    Pure Sensory Format Contract (Default):
        "Aromas: {aromas_str}. Palate: {structure_str}."

    Varietal-Anchored Contract (Optional):
        "Varietal: {variety}. Aromas: {aromas_str}. Palate: {structure_str}."

    Fallback Contract (for ~7.8% non-evaluative / aroma-less reviews):
        "Profile: balanced everyday wine with neutral fruit."

    Args:
        variety: Grape variety name (e.g., 'Cabernet Sauvignon', 'Chardonnay').
        profile: Dictionary or Pydantic WineSensoryExtraction instance with keys:
                 - aromas: List[str] or List[ExtractedAroma]
                 - acidity: Literal["low", "medium", "high", "not_mentioned"]
                 - tannins: Literal["low", "medium", "high", "not_mentioned"]
                 - body: Literal["light", "medium", "full", "not_mentioned"]
                 - oak: Literal["present", "absent", "not_mentioned"]
        include_variety: If True, prefixes 'Varietal: {variety}.'. Default False (Pure Sensory).

    Returns:
        Standardized canonical sensory string.
    """
    # Clean variety
    variety_clean = str(variety).strip() if variety is not None else ""
    if not variety_clean or variety_clean.lower() in ("nan", "none", "unknown", ""):
        variety_clean = "Unknown"

    # Support Pydantic model polymorphic extraction
    if hasattr(profile, "model_dump"):
        p_dict = profile.model_dump()
    elif hasattr(profile, "dict"):
        p_dict = profile.dict()
    elif isinstance(profile, dict):
        p_dict = profile
    else:
        p_dict = {}

    # Extract aroma descriptors with defensive guards against None / non-iterable
    raw_aromas = p_dict.get("aromas") or []
    if not isinstance(raw_aromas, (list, tuple, set)):
        raw_aromas = []

    clean_aromas: List[str] = []
    for item in raw_aromas:
        if isinstance(item, dict):
            aroma_val = str(item.get("aroma", "")).strip().lower()
        elif hasattr(item, "aroma"):
            aroma_val = str(getattr(item, "aroma", "")).strip().lower()
        else:
            aroma_val = str(item).strip().lower()
        if aroma_val and aroma_val not in clean_aromas:
            clean_aromas.append(aroma_val)

    # Extract palate attributes with defensive fallback for None
    acidity = str(p_dict.get("acidity") or "not_mentioned").strip().lower()
    tannins = str(p_dict.get("tannins") or "not_mentioned").strip().lower()
    body = str(p_dict.get("body") or "not_mentioned").strip().lower()
    oak = str(p_dict.get("oak") or "not_mentioned").strip().lower()

    # Normalize invalid or None string representations
    if acidity in ("none", "nan", "null"): acidity = "not_mentioned"
    if tannins in ("none", "nan", "null"): tannins = "not_mentioned"
    if body in ("none", "nan", "null"): body = "not_mentioned"
    if oak in ("none", "nan", "null"): oak = "not_mentioned"

    # Rule: 7.8% Non-evaluative review fallback
    has_no_aromas = len(clean_aromas) == 0
    has_no_palate = (
        body in ("not_mentioned", "")
        and acidity in ("not_mentioned", "")
        and tannins in ("not_mentioned", "")
        and oak in ("not_mentioned", "")
    )
    if has_no_aromas and has_no_palate:
        if include_variety:
            return f"Wine style: {variety_clean}. Profile: balanced everyday wine with neutral fruit."
        return "Profile: balanced everyday wine with neutral fruit."

    # Aromas clause
    aromas_str = ", ".join(clean_aromas) if clean_aromas else "subtle fruit"

    # Palate structure clause
    traits: List[str] = []
    if acidity in ("low", "medium", "high"):
        traits.append(f"{acidity} acidity")
    if tannins in ("low", "medium", "high"):
        traits.append(f"{tannins} tannins")
    if body in ("light", "medium", "full"):
        traits.append(f"{body} body")
    if oak == "present":
        traits.append("oaked")
    elif oak == "absent":
        traits.append("unoaked")

    structure_str = ", ".join(traits) if traits else "balanced structure"

    if include_variety:
        return f"Varietal: {variety_clean}. Aromas: {aromas_str}. Palate: {structure_str}."
    return f"Aromas: {aromas_str}. Palate: {structure_str}."


# ---------------------------------------------------------------------------
# 2. Strict L2 Normalization with Zero-Norm & Epsilon Guardrails
# ---------------------------------------------------------------------------

def normalize_l2(embeddings: np.ndarray, eps: float = 1e-12) -> np.ndarray:
    """
    Applies L2 normalization to dense embedding vectors:
        ||E_i|| == 1.0 (unit cosine hypersphere).

    Includes epsilon guard against division by zero and fallback assignment
    [1.0, 0, ..., 0] for degenerate zero-norm rows.

    Args:
        embeddings: NumPy array of shape (N, D) or (D,).
        eps: Epsilon guardrail constant (default: 1e-12).

    Returns:
        L2-normalized float32 array of shape (N, D).
    """
    emb = np.asarray(embeddings, dtype=np.float32).copy()
    was_1d = emb.ndim == 1
    if was_1d:
        emb = emb.reshape(1, -1)

    n_samples, dim = emb.shape
    if n_samples == 0:
        return emb

    # Compute Euclidean L2 norms
    norms = np.linalg.norm(emb, axis=1, keepdims=True)

    # Detect zero-norm or sub-epsilon rows
    zero_mask = (norms < eps).squeeze(axis=1)
    if np.any(zero_mask):
        n_zero = int(np.sum(zero_mask))
        logger.warning(
            "Encountered %d zero-norm embeddings; assigning canonical unit vector [1, 0, ...].",
            n_zero,
        )
        emb[zero_mask, :] = 0.0
        emb[zero_mask, 0] = 1.0
        norms[zero_mask] = 1.0

    # Normalization with numerical clamp
    normalized = emb / np.maximum(norms, eps)

    if was_1d:
        return normalized.squeeze(axis=0).astype(np.float32)
    return normalized.astype(np.float32)


# ---------------------------------------------------------------------------
# 3. Model Loading & Bi-Encoder Dense Embedding
# ---------------------------------------------------------------------------

def load_embedding_model(
    model_name: str = DEFAULT_MODEL_NAME,
    device: Optional[str] = None,
) -> Any:
    """
    Loads and caches SentenceTransformer embedding model.

    Args:
        model_name: HuggingFace model identifier (default: BAAI/bge-small-en-v1.5).
        device: Target execution device ('cpu', 'cuda', 'mps', or auto-detect if None).

    Returns:
        Loaded SentenceTransformer instance.
    """
    global _MODEL_CACHE
    cache_key = f"{model_name}_{device or 'auto'}"
    if cache_key in _MODEL_CACHE:
        return _MODEL_CACHE[cache_key]

    try:
        from sentence_transformers import SentenceTransformer
        logger.info("Loading SentenceTransformer model '%s' (device=%s)...", model_name, device)
        model = SentenceTransformer(model_name, device=device)
        _MODEL_CACHE[cache_key] = model
        return model
    except ImportError:
        logger.error(
            "package 'sentence_transformers' is not installed. "
            "Please run: pip install sentence-transformers"
        )
        raise


def compute_canonical_embeddings(
    canonical_strings: Sequence[str],
    model_name: str = DEFAULT_MODEL_NAME,
    batch_size: int = 256,
    device: Optional[str] = None,
    show_progress: bool = False,
) -> np.ndarray:
    """
    Encodes canonical sensory strings using BAAI/bge-small-en-v1.5 into strictly 384D
    L2-normalized float32 vectors.

    Args:
        canonical_strings: Sequence of standardized sensory strings.
        model_name: Model identifier (default: BAAI/bge-small-en-v1.5).
        batch_size: Batch size for encoding (default: 256).
        device: Target computation device.
        show_progress: Whether to show progress bar during inference.

    Returns:
        embeddings: Strictly (N, 384) float32 array normalized to unit sphere.
    """
    safe_texts = [str(s) if s is not None else "" for s in canonical_strings]
    n_samples = len(safe_texts)

    if n_samples == 0:
        return np.zeros((0, DEFAULT_EMBEDDING_DIM), dtype=np.float32)

    try:
        model = load_embedding_model(model_name=model_name, device=device)
        raw_embs = model.encode(
            safe_texts,
            batch_size=batch_size,
            show_progress_bar=show_progress,
            normalize_embeddings=False,  # We apply strict normalize_l2 with zero-guard
        )
        embs_f32 = np.asarray(raw_embs, dtype=np.float32)
        # Verify 384D dimensionality
        if embs_f32.shape[1] != DEFAULT_EMBEDDING_DIM:
            raise ValueError(
                f"Model '{model_name}' produced {embs_f32.shape[1]}D embeddings; "
                f"expected strictly {DEFAULT_EMBEDDING_DIM}D."
            )
        return normalize_l2(embs_f32)
    except Exception as e:
        logger.warning(
            "SentenceTransformer encoding failed (%s). Falling back to CPU TF-IDF + TruncatedSVD.",
            e,
        )
        return compute_dense_embeddings(
            texts=safe_texts,
            embedding_dim=DEFAULT_EMBEDDING_DIM,
            use_sentence_transformers=False,
        )


# ---------------------------------------------------------------------------
# 4. Backward-Compatible Dense Embedding Function
# ---------------------------------------------------------------------------

def compute_dense_embeddings(
    texts: Union[pd.DataFrame, pd.Series, Sequence[str]],
    aroma_matrix: Optional[csr_matrix] = None,
    embedding_dim: int = DEFAULT_EMBEDDING_DIM,
    use_sentence_transformers: bool = False,
    model_name: str = DEFAULT_MODEL_NAME,
    max_features: int = DEFAULT_MAX_FEATURES,
    aroma_weight: float = DEFAULT_AROMA_WEIGHT,
    n_iter: int = 2,
    random_state: int = CLUSTERING_RANDOM_STATE,
) -> np.ndarray:
    """
    Computes dense 384D semantic embeddings combining descriptions and aroma tokens.
    Maintains full backward compatibility with legacy pipelines and provides high-speed
    TF-IDF + TruncatedSVD fallback.

    Args:
        texts: DataFrame, Series, or sequence of wine review descriptions.
        aroma_matrix: Optional pre-extracted CSR aroma matrix from lexicon.py.
        embedding_dim: Target vector dimensionality (default: 384).
        use_sentence_transformers: Whether to attempt SentenceTransformer encoding.
        model_name: HuggingFace model identifier if using SentenceTransformer.
        max_features: Maximum TF-IDF unigram and bigram vocabulary terms (default: 3000).
        aroma_weight: Relative weighting applied to sommelier aroma features (default: 2.0).
        n_iter: Randomized SVD power iteration count.
        random_state: Deterministic random seed.

    Returns:
        embeddings: L2-normalized float32 array of shape (N, embedding_dim).
    """
    if isinstance(texts, pd.DataFrame):
        if "description" in texts.columns:
            series = texts["description"].fillna("").astype(str)
        else:
            series = pd.Series([""] * len(texts))
        safe_texts = series.tolist()
    elif isinstance(texts, pd.Series):
        safe_texts = texts.fillna("").astype(str).tolist()
    else:
        safe_texts = [str(t) if t is not None else "" for t in texts]

    n_samples = len(safe_texts)

    if n_samples == 0:
        return np.zeros((0, embedding_dim), dtype=np.float32)

    # Edge case: single sample
    if n_samples == 1:
        res = np.zeros((1, embedding_dim), dtype=np.float32)
        res[0, 0] = 1.0
        return res

    # Branch 1: SentenceTransformer if explicitly requested & installed
    if use_sentence_transformers:
        try:
            return compute_canonical_embeddings(
                canonical_strings=safe_texts,
                model_name=model_name,
                batch_size=256,
            )
        except Exception as e:
            logger.warning(
                "sentence_transformers failed (%s). Falling back to TF-IDF + TruncatedSVD.",
                e,
            )

    # Branch 2: High-speed TF-IDF + Sommelier Aroma Lexicon + TruncatedSVD
    logger.info("Extracting TF-IDF text features (max_features=%d)...", max_features)
    min_df = 2 if n_samples >= 10 else 1
    tfidf = TfidfVectorizer(
        max_features=max_features,
        stop_words="english",
        min_df=min_df,
        ngram_range=(1, 2),
        dtype=np.float32,
    )
    try:
        X_tfidf = tfidf.fit_transform(safe_texts)
    except ValueError:
        X_tfidf = csr_matrix((n_samples, 0), dtype=np.float32)

    # Automatically extract aroma matrix if not provided
    if aroma_matrix is None:
        try:
            from data_pipeline.lexicon import extract_aroma_matrix
            aroma_matrix, _ = extract_aroma_matrix(safe_texts)
        except Exception as e:
            logger.debug("Could not auto-extract aroma matrix: %s", e)
            aroma_matrix = None

    # Fuse with aroma matrix if available
    if aroma_matrix is not None:
        logger.info("Fusing sommelier aroma matrix (weight=%.1f)...", aroma_weight)
        scaled_aroma = aroma_matrix.multiply(aroma_weight)
        X_combined = hstack([X_tfidf, scaled_aroma]).tocsr()
    else:
        X_combined = X_tfidf

    # Determine feasible SVD components
    max_components = min(X_combined.shape[1] - 1, n_samples - 1)
    if max_components < 1:
        emb = np.zeros((n_samples, embedding_dim), dtype=np.float32)
        emb[:, 0] = 1.0
        return emb

    actual_dim = min(embedding_dim, max_components)
    logger.info(
        "Fitting TruncatedSVD (%d -> %dD, n_iter=%d)...",
        X_combined.shape[1],
        actual_dim,
        n_iter,
    )
    svd = TruncatedSVD(
        n_components=actual_dim,
        algorithm="randomized",
        n_iter=n_iter,
        random_state=random_state,
    )
    emb = svd.fit_transform(X_combined)

    # Zero-pad if actual_dim < embedding_dim
    if emb.shape[1] < embedding_dim:
        pad = np.zeros((n_samples, embedding_dim - emb.shape[1]), dtype=np.float32)
        emb = np.hstack([emb, pad])

    # Enforce strict L2 normalization with zero-guard
    return normalize_l2(emb)


def extract_wine_embeddings(
    df: pd.DataFrame,
    aroma_matrix: Optional[csr_matrix] = None,
    **kwargs,
) -> np.ndarray:
    """Convenience wrapper accepting pipeline DataFrame."""
    return compute_dense_embeddings(df, aroma_matrix=aroma_matrix, **kwargs)
