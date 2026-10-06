"""
data_pipeline/embedding.py

Feature 5: Dense Vector Embeddings (384D).
Combines review descriptions and UC Davis aroma bi-grams into dense semantic vectors.
Guarantees:
- Output shape is strictly (N, embedding_dim) where embedding_dim defaults to 384.
- Output dtype is strictly float32.
- All vectors are L2-normalized: ||E_i|| == 1.0 (unit norm).
- Fuses sommelier aroma lexicon features (weighted 2.0x).
- High throughput on CPU via TF-IDF + TruncatedSVD.
- Optional SentenceTransformer pluggability if installed and requested.
"""

from __future__ import annotations

import logging
from typing import Optional, Sequence, Union

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from data_pipeline.config import CLUSTERING_RANDOM_STATE

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_DIM = 384
DEFAULT_MAX_FEATURES = 3000
DEFAULT_AROMA_WEIGHT = 2.0


def compute_dense_embeddings(
    texts: Union[pd.DataFrame, pd.Series, Sequence[str]],
    aroma_matrix: Optional[csr_matrix] = None,
    embedding_dim: int = DEFAULT_EMBEDDING_DIM,
    use_sentence_transformers: bool = False,
    model_name: str = "all-MiniLM-L6-v2",
    max_features: int = DEFAULT_MAX_FEATURES,
    aroma_weight: float = DEFAULT_AROMA_WEIGHT,
    n_iter: int = 2,
    random_state: int = CLUSTERING_RANDOM_STATE,
) -> np.ndarray:
    """
    Computes dense 384D semantic embeddings combining descriptions and aroma tokens.

    Args:
        texts: DataFrame, Series, or sequence of wine review descriptions.
        aroma_matrix: Optional pre-extracted CSR aroma matrix from lexicon.py.
        embedding_dim: Target vector dimensionality (default: 384).
        use_sentence_transformers: Whether to attempt SentenceTransformer encoding.
        model_name: HuggingFace model identifier if using SentenceTransformer.
        max_features: Maximum TF-IDF unigram and bigram vocabulary terms (default: 3000).
        aroma_weight: Relative weighting applied to sommelier aroma features (default: 2.0).
        n_iter: Randomized SVD power iteration count (2 recommended for <30s CPU runtime).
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
            from sentence_transformers import SentenceTransformer

            logger.info("Loading SentenceTransformer model '%s'...", model_name)
            st_model = SentenceTransformer(model_name)
            raw_emb = st_model.encode(
                safe_texts,
                batch_size=256,
                show_progress_bar=False,
                normalize_embeddings=True,
            )
            return raw_emb.astype(np.float32)
        except ImportError:
            logger.warning(
                "sentence_transformers not installed. Falling back to TF-IDF + TruncatedSVD."
            )

    # Branch 2: High-speed TF-IDF + Sommelier Aroma Lexicon + TruncatedSVD (Production Default)
    logger.info("Extracting TF-IDF text features (max_features=%d)...", max_features)
    min_df = 2 if n_samples >= 10 else 1
    tfidf = TfidfVectorizer(
        max_features=max_features,
        stop_words="english",
        min_df=min_df,
        ngram_range=(1, 2),
        dtype=np.float32,
    )
    X_tfidf = tfidf.fit_transform(safe_texts)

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
        # Fallback for degenerate inputs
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

    # Guard against zero-norm rows before L2 normalization
    norms = np.linalg.norm(emb, axis=1, keepdims=True)
    zero_mask = (norms == 0).squeeze(axis=1)
    if np.any(zero_mask):
        emb[zero_mask, 0] = 1.0

    # L2-normalization for cosine unit sphere distance metric
    emb_norm = normalize(emb, norm="l2", axis=1).astype(np.float32)
    return emb_norm


def extract_wine_embeddings(
    df: pd.DataFrame,
    aroma_matrix: Optional[csr_matrix] = None,
    **kwargs,
) -> np.ndarray:
    """Convenience wrapper accepting pipeline DataFrame."""
    return compute_dense_embeddings(df, aroma_matrix=aroma_matrix, **kwargs)
