"""
data_pipeline/ingest.py

Wine Review CSV Data Ingestion, Missing Price Imputation, and Text Sanitization.
Fulfills Milestone 1 Feature 1:
- Ingests raw CSV data (129,971 records)
- Zero data loss: preserves all rows
- Hierarchical missing price imputation ((variety, country) -> variety -> global median)
- NFKD Unicode text sanitization and normalization
- Strict memory-aligned typing (float32 scores/prices, string IDs)
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Optional, Union

import numpy as np
import pandas as pd

from data_pipeline.config import (
    CATEGORICAL_FILL_COLS,
    DEFAULT_PRICE_FALLBACK,
    PROJECT_ROOT,
    RAW_DATA_PATH,
)


def sanitize_text(text: Optional[str]) -> str:
    """
    Normalizes accents, diacritics, typographical punctuation, and whitespace.

    Args:
        text: Input review text or None.

    Returns:
        Cleaned, normalized ASCII-compatible string, or empty string for invalid inputs.
    """
    if text is None or not isinstance(text, str):
        return ""

    # NFKD decomposition separates base characters and combining diacritics
    normalized = unicodedata.normalize("NFKD", text)
    # Strip combining diacritical marks (accents, umlauts, cedillas, etc.)
    cleaned = "".join(c for c in normalized if not unicodedata.combining(c))

    # Standardize typographical punctuation and soft hyphens
    cleaned = (
        cleaned.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", " ")
        .replace("\xad", "")
    )

    # Collapse arbitrary whitespace, tabs, and newlines
    return " ".join(cleaned.split()).strip()


def impute_missing_prices(
    df: pd.DataFrame,
    default_price: float = DEFAULT_PRICE_FALLBACK,
) -> pd.DataFrame:
    """
    Imputes missing prices using a 3-tier hierarchical fallback:
    1. Median price by (variety, country)
    2. Median price by variety
    3. Global median price fallback (default_price if all null)

    Preserves 100% of records and guarantees df['price'].isna().sum() == 0.

    Args:
        df: Input DataFrame containing 'price' and optionally 'variety' and 'country'.
        default_price: Fallback price if entire dataset has null prices.

    Returns:
        DataFrame with imputed prices cast strictly to np.float32.
    """
    df_clean = df.copy()

    if "price" not in df_clean.columns:
        raise ValueError("DataFrame missing required column: 'price'")

    # Fast-path for empty or all-NaN prices to avoid NumPy slice warnings
    if df_clean["price"].isna().all():
        df_clean["price"] = np.float32(default_price)
        return df_clean

    valid_prices = df_clean["price"].dropna()
    global_median = float(valid_prices.median()) if len(valid_prices) > 0 else default_price
    if pd.isna(global_median):
        global_median = default_price

    # Level 1: (variety, country) median
    if "variety" in df_clean.columns and "country" in df_clean.columns:
        vc_median = df_clean.groupby(["variety", "country"])["price"].transform("median")
        df_clean["price"] = df_clean["price"].fillna(vc_median)

    # Level 2: variety median
    if "variety" in df_clean.columns:
        v_median = df_clean.groupby("variety")["price"].transform("median")
        df_clean["price"] = df_clean["price"].fillna(v_median)

    # Level 3: global median
    df_clean["price"] = df_clean["price"].fillna(global_median)

    # Cast to strict float32
    df_clean["price"] = df_clean["price"].astype(np.float32)
    return df_clean


def load_raw_data(
    csv_path: Optional[Union[str, Path]] = None,
    sanitize: bool = True,
    default_price: float = DEFAULT_PRICE_FALLBACK,
) -> pd.DataFrame:
    """
    Loads, sanitizes, and prepares wine reviews DataFrame from CSV.

    Args:
        csv_path: Path to CSV file. Defaults to data/raw/winemag-data-130k-v2.csv.
        sanitize: Whether to run text sanitization on descriptions.
        default_price: Fallback price if no price data is present.

    Returns:
        Cleaned pd.DataFrame with all records preserved and strict types.

    Raises:
        FileNotFoundError: If the specified CSV does not exist.
        ValueError: If required columns are missing.
    """
    if csv_path is None:
        target_path = RAW_DATA_PATH
    else:
        target_path = Path(csv_path)

    if not target_path.exists():
        # Fallback check relative to project root
        alt_path = PROJECT_ROOT / target_path
        if alt_path.exists():
            target_path = alt_path
        else:
            raise FileNotFoundError(f"Raw wine data CSV not found at {target_path.resolve()}")

    # Read CSV
    df = pd.read_csv(target_path, encoding="utf-8")

    # Generate or retain string ID
    if "Unnamed: 0" in df.columns:
        df["id"] = df["Unnamed: 0"].astype(str)
    elif "id" not in df.columns:
        df["id"] = [str(i) for i in range(len(df))]

    # Impute missing prices
    df = impute_missing_prices(df, default_price=default_price)

    # Points cast to strict float32
    if "points" in df.columns:
        df["points"] = df["points"].astype(np.float32)

    # Categorical null fills
    for col in CATEGORICAL_FILL_COLS:
        if col in df.columns:
            df[col] = df[col].fillna("Unknown")

    # Description sanitization
    if sanitize and "description" in df.columns:
        df["description"] = [sanitize_text(d) for d in df["description"]]

    return df
