"""
Forensic Audit Runtime Tracing Script for Milestone 1.
Tests dynamic calculation, perturbation resilience, and checks for shortcuts or facades.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import time
import numpy as np
import pandas as pd

from data_pipeline.ingest import impute_missing_prices, load_raw_data, sanitize_text
from data_pipeline.lexicon import (
    AROMA_LEXICON,
    AROMA_VOCABULARY,
    extract_aroma_bigrams,
    extract_aroma_matrix,
    batch_extract_aroma_tags,
    get_aroma_profile,
)
from data_pipeline.clustering import (
    ClusteringConfig,
    evaluate_optimal_k,
    fit_macro_clusters,
    auto_label_clusters,
    run_macro_clustering,
)


def test_dynamic_imputation():
    print("=== TEST 1: DYNAMIC IMPUTATION ===")
    # 1. Base input
    df1 = pd.DataFrame({
        "variety": ["GrapeX", "GrapeX", "GrapeY", "GrapeZ"],
        "country": ["Country1", "Country1", "Country2", "Country3"],
        "price": [100.0, 200.0, 30.0, np.nan],
    })
    res1 = impute_missing_prices(df1)
    val1 = res1.loc[3, "price"]
    print(f"res1 GrapeZ imputed price: {val1}")
    assert val1 == 100.0, f"Expected 100.0, got {val1}"

    # 2. Perturbed input: changing valid prices must dynamically change the imputed output
    df2 = pd.DataFrame({
        "variety": ["GrapeX", "GrapeX", "GrapeY", "GrapeZ"],
        "country": ["Country1", "Country1", "Country2", "Country3"],
        "price": [10.0, 20.0, 300.0, np.nan],
    })
    res2 = impute_missing_prices(df2)
    val2 = res2.loc[3, "price"]
    print(f"res2 GrapeZ imputed price: {val2}")
    assert val2 == 20.0, f"Expected 20.0, got {val2}"
    assert val1 != val2, "Imputation is not dynamic!"

    # 3. Hierarchy verification: (variety, country) vs variety vs global
    df3 = pd.DataFrame({
        "variety": ["V1", "V1", "V1", "V2", "V3"],
        "country": ["C1", "C1", "C2", "C2", "C3"],
        "price": [50.0, np.nan, 80.0, np.nan, np.nan],
    })
    res3 = impute_missing_prices(df3)
    print("res3 imputed prices:", res3["price"].tolist())
    assert res3.loc[1, "price"] == 50.0
    assert res3.loc[3, "price"] == 65.0
    assert res3.loc[4, "price"] == 65.0
    assert res3["price"].dtype == np.float32

    # 4. Default price fallback when all are NaN
    df_all_nan = pd.DataFrame({
        "variety": ["V1", "V2"],
        "country": ["C1", "C2"],
        "price": [np.nan, np.nan],
    })
    res_nan = impute_missing_prices(df_all_nan, default_price=42.5)
    assert (res_nan["price"] == 42.5).all()
    print("Dynamic imputation verified successfully!\n")


def test_dynamic_text_sanitization():
    print("=== TEST 2: DYNAMIC TEXT SANITIZATION ===")
    test_cases = [
        ("Crème brûlée & Grüner Veltliner", "Creme brulee & Gruner Veltliner"),
        ("‘Single-quote’ and “double-quote”", "'Single-quote' and \"double-quote\""),
        ("Em—dash and en–dash", "Em dash and en-dash"),
        ("  Whitespace   \n\t  normalization   ", "Whitespace normalization"),
        ("", ""),
        (None, ""),
        (12345, ""),
    ]
    for inp, exp in test_cases:
        actual = sanitize_text(inp)
        print(f"Input: {ascii(inp)[:40]} -> Cleaned: {repr(actual)}")
        assert actual == exp, f"Expected {repr(exp)}, got {repr(actual)}"
    print("Dynamic sanitization verified successfully!\n")


def test_dynamic_aroma_extraction():
    print("=== TEST 3: DYNAMIC AROMA EXTRACTION ON ARBITRARY INPUTS ===")
    # Arbitrary synthetic inputs with novel phrasing, order, casing, punctuation
    sentence1 = "Intense aromas of CRUSHED GRAVEL with wet stone, white pepper, and baking spice."
    tags1 = extract_aroma_bigrams(sentence1)
    print("Tags 1:", tags1)
    assert tags1 == ["crushed gravel", "wet stone", "white pepper", "baking spice"]

    # Boundary test: substring matches should NOT match
    sentence2 = "The stonework and peppery gravelike soil was interesting."
    tags2 = extract_aroma_bigrams(sentence2)
    print("Tags 2 (should be empty):", tags2)
    assert "wet stone" not in tags2
    assert "crushed gravel" not in tags2
    assert len(tags2) == 0

    # Test perturbation: modify sentence with novel aroma terms
    sentence3 = "Hints of star anise, cinnamon and black currant on the palate."
    tags3 = extract_aroma_bigrams(sentence3)
    print("Tags 3:", tags3)
    assert "star anise" in tags3
    assert "cinnamon" in tags3
    assert "black currant" in tags3

    # Batch extraction verification (CountVectorizer n-gram decomposition)
    batch_texts = [
        "Aromas of meyer lemon, green apple and french oak.",
        "Dark plum, vanilla bean and cigar box with firm tannins.",
        "Just a plain wine description without aroma keywords.",
    ]
    batch_tags = batch_extract_aroma_tags(batch_texts)
    print("Batch tags:", batch_tags)
    assert "meyer lemon" in batch_tags[0]
    assert "green apple" in batch_tags[0]
    assert "french oak" in batch_tags[0]
    assert "cigar box" in batch_tags[1]
    assert "vanilla bean" in batch_tags[1]
    assert len(batch_tags[2]) == 0

    # Aroma profile calculation
    profile = get_aroma_profile(["meyer lemon", "green apple", "french oak"])
    print("Profile:", profile)
    assert "fruity" in profile
    assert "oak" in profile
    assert round(sum(profile.values()), 4) == 1.0
    print("Dynamic aroma extraction verified successfully!\n")


def test_dynamic_clustering_evaluation():
    print("=== TEST 4: DYNAMIC CLUSTERING EVALUATION ===")
    # Generate 3 well-separated clusters in 16D space
    np.random.seed(123)
    c1 = np.random.normal(loc=-10.0, scale=0.5, size=(40, 16))
    c2 = np.random.normal(loc=0.0, scale=0.5, size=(40, 16))
    c3 = np.random.normal(loc=10.0, scale=0.5, size=(40, 16))
    X_3clusters = np.vstack([c1, c2, c3]).astype(np.float32)

    # If we evaluate with k in [2, 5], the optimal k should naturally be 3
    opt_k, metrics = evaluate_optimal_k(X_3clusters, k_min=2, k_max=5, random_state=42)
    print(f"Optimal k evaluated on 3-cluster synthetic data: {opt_k}")
    print(f"Metrics keys: {list(metrics.keys())}")
    for k, m in metrics.items():
        print(f"  k={k}: CH={m['calinski_harabasz']:.1f}, DB={m['davies_bouldin']:.2f}, Sil={m['silhouette']:.2f}, Comp={m['composite_score']:.3f}")
    assert 2 <= opt_k <= 5
    assert opt_k == 3, f"Expected dynamic optimal k to be 3 for 3 distinct clusters, got {opt_k}!"

    # Now generate 4 well-separated clusters
    c4 = np.random.normal(loc=20.0, scale=0.5, size=(40, 16))
    X_4clusters = np.vstack([c1, c2, c3, c4]).astype(np.float32)
    opt_k4, metrics4 = evaluate_optimal_k(X_4clusters, k_min=2, k_max=6, random_state=42)
    print(f"Optimal k evaluated on 4-cluster synthetic data: {opt_k4}")
    assert opt_k4 == 4, f"Expected dynamic optimal k to be 4 for 4 distinct clusters, got {opt_k4}!"

    # Check metric reproducibility with seed
    opt_k_repeat, metrics_repeat = evaluate_optimal_k(X_4clusters, k_min=2, k_max=6, random_state=42)
    assert opt_k_repeat == opt_k4
    for k in metrics4:
        assert metrics4[k]["calinski_harabasz"] == metrics_repeat[k]["calinski_harabasz"]
        assert metrics4[k]["davies_bouldin"] == metrics_repeat[k]["davies_bouldin"]

    print("Dynamic clustering evaluation verified successfully!\n")


def test_full_pipeline_on_real_csv():
    print("=== TEST 5: REAL DATASET VERIFICATION (data/raw/winemag-data-130k-v2.csv) ===")
    t0 = time.time()
    df = load_raw_data()
    t_load = time.time() - t0
    print(f"Loaded {len(df)} records in {t_load:.2f}s")
    assert len(df) == 129971, f"Expected 129971 rows, got {len(df)}"
    assert df["price"].isna().sum() == 0, f"Found {df['price'].isna().sum()} null prices!"
    assert df["price"].dtype == np.float32, f"Price dtype is {df['price'].dtype}, expected float32"
    assert df["points"].dtype == np.float32, f"Points dtype is {df['points'].dtype}, expected float32"
    assert "id" in df.columns
    print("Real dataset ingestion and zero-loss integrity verified successfully!\n")


if __name__ == "__main__":
    test_dynamic_imputation()
    test_dynamic_text_sanitization()
    test_dynamic_aroma_extraction()
    test_dynamic_clustering_evaluation()
    test_full_pipeline_on_real_csv()
    print("ALL FORENSIC RUNTIME CHECKS PASSED EMPIRICALLY!")
