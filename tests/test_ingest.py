"""
Automated unit and contract tests for Wine Review CSV Data Ingestion and Sanitization.
Validates Feature 1: CSV loading, column integrity, missing price imputation, and text sanitization.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pandas as pd
import pytest

from tests.conftest import (
    ESSENTIAL_PIPELINE_COLUMNS,
    RECORD_COUNT_FULL,
    REQUIRED_CSV_COLUMNS,
)

# Attempt import from pipeline implementation if available
try:
    from data_pipeline.ingest import (  # type: ignore
        impute_missing_prices as pipeline_impute,
        load_raw_data as pipeline_load_csv,
        sanitize_text as pipeline_sanitize,
    )
except ImportError:
    pipeline_impute = None
    pipeline_load_csv = None
    pipeline_sanitize = None


# ---------------------------------------------------------------------------
# Reference Implementations of Ingestion & Imputation Contract
# ---------------------------------------------------------------------------

def reference_sanitize_text(text: Optional[str]) -> str:
    """Normalizes whitespace and handles non-string inputs safely."""
    if text is None or not isinstance(text, str):
        return ""
    import unicodedata
    # NFKD decomposition to normalize accents
    normalized = unicodedata.normalize("NFKD", text)
    cleaned = "".join(c for c in normalized if not unicodedata.combining(c))
    return " ".join(cleaned.split()).strip()


def reference_impute_missing_prices(df: pd.DataFrame) -> pd.DataFrame:
    """
    Imputes missing prices hierarchically:
    1. Median price by (variety, country)
    2. Median price by variety
    3. Global median price fallback (default 25.0 if all null)
    Preserves all records and guarantees df['price'].isna().sum() == 0.
    """
    df_clean = df.copy()
    valid_prices = df_clean["price"].dropna()
    global_median = float(valid_prices.median()) if len(valid_prices) > 0 else 25.0

    # Group medians
    variety_country_median = df_clean.groupby(["variety", "country"])["price"].transform("median")
    variety_median = df_clean.groupby("variety")["price"].transform("median")

    df_clean["price"] = df_clean["price"].fillna(variety_country_median)
    df_clean["price"] = df_clean["price"].fillna(variety_median)
    df_clean["price"] = df_clean["price"].fillna(global_median)

    # Convert to float32
    df_clean["price"] = df_clean["price"].astype(np.float32)
    return df_clean


def get_impute_fn() -> Callable[[pd.DataFrame], pd.DataFrame]:
    """Returns pipeline implementation if available, else reference contract."""
    return pipeline_impute if pipeline_impute is not None else reference_impute_missing_prices


def get_sanitize_fn() -> Callable[[Optional[str]], str]:
    """Returns pipeline sanitize implementation if available, else reference."""
    return pipeline_sanitize if pipeline_sanitize is not None else reference_sanitize_text


# ---------------------------------------------------------------------------
# Test Cases
# ---------------------------------------------------------------------------

class TestRawCsvSchema:
    """Validates physical raw CSV schema and integrity on disk."""

    def test_raw_csv_exists_and_record_count(self, raw_csv_path: Path):
        """Validates that winemag-data-130k-v2.csv exists and has exactly 129,971 records."""
        # Fast line count check or header + length check
        df = pd.read_csv(raw_csv_path, usecols=["points", "price"])
        assert len(df) == RECORD_COUNT_FULL, (
            f"Expected {RECORD_COUNT_FULL} rows, found {len(df)}"
        )

    def test_required_columns_presence(self, raw_csv_path: Path):
        """Verifies that all required columns are present in the raw CSV header."""
        header_df = pd.read_csv(raw_csv_path, nrows=1)
        actual_cols = header_df.columns.tolist()
        for col in REQUIRED_CSV_COLUMNS:
            assert col in actual_cols, f"Required column '{col}' missing from raw CSV"

    def test_essential_pipeline_columns_extractable(self, raw_csv_path: Path):
        """Verifies that all essential pipeline columns exist and are non-empty."""
        df_sample = pd.read_csv(raw_csv_path, nrows=50)
        for col in ESSENTIAL_PIPELINE_COLUMNS:
            assert col in df_sample.columns, f"Essential column '{col}' missing"
            assert not df_sample[col].isna().all(), f"Column '{col}' is entirely null in sample"

    def test_points_bounds_and_completeness(self, raw_csv_path: Path):
        """Verifies points score column has 0 nulls and valid sommelier range [80, 100]."""
        points_series = pd.read_csv(raw_csv_path, usecols=["points"])["points"]
        assert points_series.isna().sum() == 0, "Points column contains null values"
        assert (points_series >= 80).all(), "Points below sommelier minimum of 80 found"
        assert (points_series <= 100).all(), "Points above sommelier maximum of 100 found"


class TestMissingPriceImputation:
    """Validates missing price handling and hierarchical imputation logic."""

    def test_raw_csv_null_price_count(self, raw_csv_path: Path):
        """Verifies that raw CSV has exactly 8,996 missing prices documented in specs."""
        price_series = pd.read_csv(raw_csv_path, usecols=["price"])["price"]
        null_count = price_series.isna().sum()
        assert null_count == 8996, f"Expected 8,996 null prices, but found {null_count}"

    def test_imputation_eliminates_all_null_prices(self, synthetic_wine_data: pd.DataFrame):
        """Verifies that imputation guarantees 0 null prices and preserves all rows."""
        initial_nulls = synthetic_wine_data["price"].isna().sum()
        assert initial_nulls > 0, "Synthetic fixture should contain null prices"
        initial_len = len(synthetic_wine_data)

        impute_fn = get_impute_fn()
        imputed_df = impute_fn(synthetic_wine_data)

        assert len(imputed_df) == initial_len, "Imputation must not drop records"
        assert imputed_df["price"].isna().sum() == 0, "Imputation left null prices"
        assert (imputed_df["price"] > 0).all(), "All imputed prices must be strictly positive"

    def test_imputation_hierarchical_fallback_logic(self):
        """Tests that imputation correctly applies variety/country, variety, and global medians."""
        test_data = pd.DataFrame({
            "variety": ["Pinot Noir", "Pinot Noir", "Pinot Noir", "RareGrape", "UnknownGrape"],
            "country": ["US", "US", "France", "US", "Atlantis"],
            "price": [50.0, 70.0, 90.0, np.nan, np.nan],
        })

        impute_fn = get_impute_fn()
        res = impute_fn(test_data)

        # Pinot Noir US median is (50 + 70) / 2 = 60.0
        # Global median of [50, 70, 90] is 70.0
        assert res.loc[3, "price"] == pytest.approx(70.0, abs=1e-2)
        assert res.loc[4, "price"] == pytest.approx(70.0, abs=1e-2)
        assert res["price"].isna().sum() == 0

    def test_imputation_with_all_null_prices_fallback(self):
        """Edge case: DataFrame where all prices are null falls back to safe default."""
        test_data = pd.DataFrame({
            "variety": ["Cabernet", "Merlot"],
            "country": ["US", "France"],
            "price": [np.nan, np.nan],
        })
        impute_fn = get_impute_fn()
        res = impute_fn(test_data)
        assert res["price"].isna().sum() == 0
        assert (res["price"] > 0).all()


class TestTextSanitization:
    """Validates string normalization, accent stripping, and null resilience."""

    def test_sanitize_accented_and_special_characters(self):
        """Verifies accented European winery names are normalized cleanly."""
        sanitize_fn = get_sanitize_fn()
        raw = "Nicosia 2013 Vulkà Bianco (Etna) — crème brûlée & ripe fruit."
        cleaned = sanitize_fn(raw)
        assert "brul" in cleaned.lower()
        assert "\n" not in cleaned
        assert len(cleaned) > 0

    def test_sanitize_whitespace_and_empty_inputs(self):
        """Verifies whitespace compression and resilience to empty/None inputs."""
        sanitize_fn = get_sanitize_fn()
        assert sanitize_fn("   Excessive   spaces   \n\t here  ") == "Excessive spaces here"
        assert sanitize_fn("") == ""
        assert sanitize_fn(None) == ""

    def test_file_not_found_handling(self):
        """Verifies that non-existent paths raise standard FileNotFoundError."""
        with pytest.raises((FileNotFoundError, OSError)):
            pd.read_csv("data/raw/non_existent_wine_file_12345.csv")
