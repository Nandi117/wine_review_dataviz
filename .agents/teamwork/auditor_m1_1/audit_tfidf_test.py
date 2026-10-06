"""
Forensic Audit Runtime Tracing Script for Milestone 1 - Part 2: TF-IDF and Sommelier Profiling.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import numpy as np
import pandas as pd

from data_pipeline.clustering import (
    auto_label_clusters,
    classify_wine_category,
    synthesize_cluster_title,
    generate_cluster_profiles,
    extract_cluster_aromas,
)

def test_dynamic_tfidf_and_profiling():
    print("=== TEST 6: DYNAMIC TF-IDF AND TITLE SYNTHESIS ===")

    # Group 1: Heavy citrus and mineral descriptors
    # Group 2: Heavy oak and dark fruit descriptors
    # Group 3: Floral and tropical descriptors
    descriptions = (
        ["Intense grapefruit, lime zest and crushed gravel mineral finish."] * 15 +
        ["Toasted french oak, vanilla bean, cigar box and dark plum with firm tannins."] * 15 +
        ["Orange blossom, white flower, honeysuckle and ripe pineapple."] * 15
    )
    labels = np.array([0] * 15 + [1] * 15 + [2] * 15, dtype=np.uint16)

    profiles = auto_label_clusters(descriptions, labels, k=3, top_n=3)
    print("Cluster 0 Profile:", profiles[0])
    print("Cluster 1 Profile:", profiles[1])
    print("Cluster 2 Profile:", profiles[2])

    assert any(term in profiles[0]["aromas_top"] for term in ["grapefruit", "lime", "lime zest", "gravel", "crushed gravel"])
    assert any(term in profiles[1]["aromas_top"] for term in ["oak", "french oak", "vanilla", "vanilla bean", "cigar", "plum"])
    assert any(term in profiles[2]["aromas_top"] for term in ["blossom", "orange blossom", "flower", "pineapple", "honeysuckle"])

    # Test title synthesis dynamic variation
    title_citrus_white = synthesize_cluster_title(
        dominant_type="Whites",
        top_aromas=[{"term": "lime zest"}, {"term": "gravel"}],
        dominant_variety="Riesling",
        avg_points=89.0,
        avg_price=22.0,
    )
    print("Synthesized White Title:", title_citrus_white)

    title_oaked_red = synthesize_cluster_title(
        dominant_type="Reds",
        top_aromas=[{"term": "french oak"}, {"term": "blackberry"}],
        dominant_variety="Cabernet Sauvignon",
        avg_points=93.5,
        avg_price=75.0,
    )
    print("Synthesized Red Title:", title_oaked_red)

    assert "Whites" in title_citrus_white
    assert "Reds" in title_oaked_red
    assert "Bold" in title_oaked_red or "Rich" in title_oaked_red

    # Dynamic variety classification
    assert classify_wine_category(pd.Series(["Pinot Noir", "Cabernet Sauvignon", "Merlot"])) == "Reds"
    assert classify_wine_category(pd.Series(["Chardonnay", "Sauvignon Blanc", "Riesling"])) == "Whites"
    assert classify_wine_category(pd.Series(["Rosé", "Rose", "Pinot Noir"])) == "Rosés"
    assert classify_wine_category(pd.Series(["Champagne Blend", "Prosecco", "Cava"])) == "Sparkling"

    print("Dynamic TF-IDF and Profiling verified successfully!\n")

if __name__ == "__main__":
    test_dynamic_tfidf_and_profiling()
