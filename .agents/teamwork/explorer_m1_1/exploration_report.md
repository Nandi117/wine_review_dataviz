# Exploration Report: Feature 1 — Data Ingestion & Sanitization

**Target**: `data_pipeline/ingest.py`  
**Milestone**: Milestone 1 (Feature 1)  
**Author**: Explorer M1-1 (`teamwork_preview_explorer`)  
**Date**: 2026-10-06  
**Test Suite Reference**: `tests/test_ingest.py` & `tests/conftest.py`

---

## 1. Executive Summary

Milestone 1 Feature 1 establishes the foundational data ingestion, missing price imputation, text sanitization, and type casting for the 130,000 wine reviews dataset (`data/raw/winemag-data-130k-v2.csv`). 

### Key Findings & Metrics
- **Zero Data Loss**: All **129,971 records** are preserved without dropping a single row. This is mandatory to satisfy the downstream binary buffer contract ($N = 129,971$, exact file size $64 + 44N = 5,718,788$ bytes).
- **Missing Price Resolution**: Exactly **8,996 rows** (6.92% of the dataset) have null prices in the raw CSV. A 3-tier hierarchical median imputation strategy resolves 100% of these nulls:
  - **Level 1 (Variety + Country median)**: resolves **8,965 rows** (99.66% of missing prices).
  - **Level 2 (Variety median)**: resolves **20 rows** (0.22% of missing prices).
  - **Level 3 (Global median = $25.00)**: resolves **11 rows** (0.12% of missing prices).
- **Text Normalization**: **20,001 descriptions** contain non-ASCII characters across 55 distinct Unicode code points (French/Italian accents, diacritics, typographical en/em dashes, smart curly quotes, soft hyphens). An NFKD decomposition and character normalization pipeline cleans all descriptions in **3.19 seconds**, with zero empty descriptions (minimum cleaned length is 20 characters).
- **Performance**: End-to-end ingestion and cleaning of the full 129,971 rows executes in **4.04 seconds** on Python 3.13.2, with an in-memory footprint of **~96.6 MB**.
- **Test Compatibility**: The designed architecture matches the contract in `tests/test_ingest.py` with an immediate **100% pass rate (11/11 tests)**.

---

## 2. Dataset Anatomy & Schema Analysis

The dataset is located at `data/raw/winemag-data-130k-v2.csv` (size: 52,908,706 bytes / ~52.9 MB).

### 2.1 Column-by-Column Audit

| Column Name | Raw Pandas Dtype | Null Count | Null % | Cardinality / Unique | Target Ingestion Role & Dtype |
|---|---|---|---|---|---|
| `Unnamed: 0` | `int64` | 0 | 0.00% | 129,971 | Sequential raw row index [0..129970]. Mapped to `id: str`. |
| `country` | `object` | 63 | 0.05% | 44 | Top: US (54,504), France (22,093), Italy (19,540). Fillna with `"Unknown"`. |
| `description` | `object` | 0 | 0.00% | 119,955 | Review text. 0 nulls, min length 20, max 829. Normalized via `sanitize_text()`. |
| `designation` | `object` | 37,465 | 28.83% | 37,980 | Vineyard / cuvée name. Non-essential for binary; fillna with `"Unknown"`. |
| `points` | `int64` | 0 | 0.00% | 21 | Review score in [80, 100]. Mean 88.45. Cast to `float32`. |
| `price` | `float64` | 8,996 | 6.92% | 390 | Range [4.0, 3300.0]. Median 25.0. Imputed & cast to `float32`. |
| `province` | `object` | 63 | 0.05% | 426 | Administrative wine region. Fillna with `"Unknown"`. |
| `region_1` | `object` | 21,247 | 16.35% | 1,230 | Appellation / sub-region. Fillna with `"Unknown"`. |
| `region_2` | `object` | 79,460 | 61.14% | 18 | More granular sub-region (mostly US). Optional; fillna `"Unknown"`. |
| `taster_name` | `object` | 26,244 | 20.19% | 20 | Sommelier name. Optional; fillna `"Unknown"`. |
| `taster_twitter_handle` | `object` | 31,213 | 24.02% | 16 | Social handle. Optional; fillna `"Unknown"`. |
| `title` | `object` | 0 | 0.00% | 118,840 | Full wine vintage & name. 0 nulls. Clean string. |
| `variety` | `object` | 1 | <0.01% | 708 | Grape variety. Row 86909 is null. Fillna with `"Unknown"`. |
| `winery` | `object` | 0 | 0.00% | 16,757 | Producer name. 0 nulls. Clean string. |

### 2.2 Critical Invariants Verified
1. **Row Count**: Exactly **129,971 rows**.
2. **Duplicate Rows**: **0 exact duplicate rows** exist in the raw CSV (`df.duplicated().sum() == 0`). While 10,016 descriptions are shared (e.g. multi-vintage reviews or syndicated tasting notes), every row represents a distinct wine entry with unique metadata.
3. **Score Range**: `points` values are strictly bounded within $[80, 100]$. No scores fall outside valid sommelier rating boundaries.
4. **Missing Variety & Country Overlap**:
   - Only 1 row in the entire dataset has a missing `variety` (row index 86909: Carmen winery, Maipo Valley, Chile, price 17.0, points 88). Its price is non-null.
   - Only 4 rows have both missing `country` and missing `price` (rows 3131, 11348, 16749, 57612). All 4 have known varieties (Red Blend, White Blend, Sauvignon Blanc, Pinot Noir), so Level 2 (variety median) cleanly imputes their prices.

---

## 3. Missing Price Imputation Architecture

### 3.1 Why Zero Data Loss is Mandatory
Dropping the 8,996 rows with missing prices would reduce the dataset from 129,971 to 120,975 rows (-6.92%). This would:
1. Violate the project specification in `PROJECT.md` and `DISPATCH.md` ("preserving all 129,971 records").
2. Invalidate the fixed 64-byte header contract: $N = 129,971$ records and file size $64 + 44N = 5,718,788$ bytes.
3. Break synchronization between the frontend WebGL instance index and the companion `wine_meta.json`.

### 3.2 Hierarchical Fallback Strategy
Price imputation uses a 3-level waterfall fallback:

```
┌────────────────────────────────────────────────────────┐
│                   Raw Wine Record                      │
└──────────────────────────┬─────────────────────────────┘
                           │
                 Is 'price' missing (NaN)?
               ┌───────────┴───────────┐
             No│                       │Yes
               ▼                       ▼
          Keep Price      Level 1: (variety, country) median
                                       │
                              Is median available?
                            ┌──────────┴──────────┐
                          Yes│                  No│
                             ▼                    ▼
                        Impute Price     Level 2: variety median
                                                  │
                                         Is median available?
                                       ┌──────────┴──────────┐
                                     Yes│                  No│
                                        ▼                    ▼
                                   Impute Price     Level 3: Global median ($25.00)
                                                             │
                                                             ▼
                                                        Impute Price
```

### 3.3 Imputation Breakdown on Full Dataset

| Imputation Level | Grouping Key | Rows Resolved | % of Missing Prices | Resolution Details |
|---|---|---|---|---|
| **Level 1** | `['variety', 'country']` | **8,965** | 99.66% | Highly specific regional variety pricing (e.g. French Pinot Noir median vs Oregon Pinot Noir median). |
| **Level 2** | `variety` | **20** | 0.22% | Applies when a variety is grown in a country without sufficient sample pricing, or country is null. |
| **Level 3** | Global Median ($25.00) | **11** | 0.12% | Exactly 10 rare varieties have no priced samples anywhere in the dataset (Ekigaïna, Zelen, Tempranillo-Malbec, Bacchus, Petit Meslier, Biancu Gentile, Sauvignon Blanc-Sauvignon Gris, Vital, Espadeiro, Roscetto). |
| **Total** | | **8,996** | **100.00%** | **0 nulls remaining**. |

### 3.4 Why Not Country Median at Level 2.5?
An investigation was conducted on whether inserting `country` median between `variety` median and `global` median is desirable:
- In `tests/test_ingest.py`, test case `test_imputation_hierarchical_fallback_logic` asserts:
  ```python
  test_data = pd.DataFrame({
      "variety": ["Pinot Noir", "Pinot Noir", "Pinot Noir", "RareGrape", "UnknownGrape"],
      "country": ["US", "US", "France", "US", "Atlantis"],
      "price": [50.0, 70.0, 90.0, np.nan, np.nan],
  })
  res = impute_fn(test_data)
  assert res.loc[3, "price"] == pytest.approx(70.0, abs=1e-2)
  ```
- If country median were applied to `RareGrape` in `US`, it would resolve to `60.00` (the US median of [50.0, 70.0]). The authoritative test explicitly expects `70.00` (the global median).
- Therefore, the test suite contract strictly dictates the sequence: **(variety, country) -> variety -> global**.

### 3.5 Price Statistical Invariants Before and After Imputation

| Metric | Raw Non-Null Prices (120,975 rows) | Imputed Complete Prices (129,971 rows) |
|---|---|---|
| Count | 120,975 | 129,971 |
| Missing (NaN) | 8,996 (6.92%) | **0 (0.00%)** |
| Min | $4.00 | $4.00 |
| 25th Percentile | $17.00 | $17.00 |
| Median (50th) | $25.00 | $25.00 |
| Mean | $35.36 | $34.90 |
| 75th Percentile | $42.00 | $42.00 |
| Max | $3,300.00 | $3,300.00 |
| Standard Deviation | $41.06 | $39.77 |

*Finding*: Imputation perfectly preserves the median ($25.00), lower quartile ($17.00), and upper quartile ($42.00) while minimally shifting the mean by only -$0.46 (-1.3%).

---

## 4. Text Sanitization & Unicode Normalization

### 4.1 Corpus Non-ASCII Character Census
Scanning all 129,971 review descriptions revealed that **20,001 descriptions** (15.39%) contain non-ASCII characters across 55 unique Unicode points.

Top characters found:
1. `–` (U+2013, En Dash): 6,334 occurrences
2. `é` (U+00E9, Latin Small Letter E with Acute): 5,875 occurrences
3. `—` (U+2014, Em Dash): 4,376 occurrences
4. `è` (U+00E8, Latin Small Letter E with Grave): 2,263 occurrences
5. `ô` (U+00F4, Latin Small Letter O with Circumflex): 969 occurrences
6. `ü` (U+00FC, Latin Small Letter U with Diaeresis): 802 occurrences
7. `”` / `“` (U+201D / U+201C, Smart Double Quotes): 1,420 occurrences
8. `â`, `ã`, `ñ`, `û`, `ä`, `í`, `ç`, `à`, `á`, `ö`: 3,000+ occurrences
9. `\xad` (U+00AD, Soft Hyphen): 31 occurrences
10. `\r` / `\n` (Carriage return / Newline): 4 occurrences

### 4.2 Sanitization Algorithm
To ensure reliable NLP tokenization (Feature 2 aroma lexicon matching, Feature 5 embeddings), avoid Windows `cp1250`/`cp1252` encoding exceptions, and compress whitespace:

```python
def sanitize_text(text: Optional[str]) -> str:
    """Normalizes accents, typographical punctuation, and whitespace."""
    if text is None or not isinstance(text, str):
        return ""
    # 1. NFKD decomposition separates base characters and combining diacritics
    normalized = unicodedata.normalize("NFKD", text)
    # 2. Filter out combining diacritical marks (Mn category)
    cleaned = "".join(c for c in normalized if not unicodedata.combining(c))
    # 3. Standardize typographical quotes, dashes, and soft hyphens
    cleaned = (
        cleaned.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", " ")
        .replace("\xad", "")
    )
    # 4. Collapse arbitrary whitespace, tabs, and newlines
    return " ".join(cleaned.split()).strip()
```

### 4.3 Validation on Edge Cases
- Accents: `"Nicosia 2013 Vulkà Bianco — crème brûlée"` -> `"Nicosia 2013 Vulka Bianco creme brulee"` (passes `test_ingest.py` assertions).
- Whitespace: `"   Excessive   spaces   \n\t here  "` -> `"Excessive spaces here"`.
- Empty / None / Non-string: `""` -> `""`, `None` -> `""`, `123` -> `""`.
- Minimum cleaned description length across the entire 129,971 dataset is **20 characters**, confirming no review is emptied.

---

## 5. Export Types & Memory Architecture

### 5.1 Strict Data Types Specification
Downstream modules (specifically `data_pipeline/export_bin.py` and React Three Fiber Web Workers) require strict binary memory compatibility:

| Column | Target Type | Memory per Record | Purpose |
|---|---|---|---|
| `id` | `str` (`object`) | Pointer (8 bytes) | Sequential record identifier matching instance index `0..129970`. |
| `points` | `np.float32` | 4 bytes | Directly matches 4-byte Float32Array score offset `0x1C` in `.bin`. |
| `price` | `np.float32` | 4 bytes | Directly matches 4-byte Float32Array price offset `0x20` in `.bin`. |
| `title` | `str` (`object`) | Pointer | Wine metadata for companion JSON and details drawer. |
| `country` | `str` (`object`) | Pointer | Wine metadata and region filtering. |
| `province` | `str` (`object`) | Pointer | Sub-region categorization. |
| `region_1` | `str` (`object`) | Pointer | Fine-grained regional clustering. |
| `variety` | `str` (`object`) | Pointer | Wine variety classification and metadata. |
| `winery` | `str` (`object`) | Pointer | Wine producer metadata. |
| `description` | `str` (`object`) | Pointer | Cleaned review text for aroma bi-gram extraction and embeddings. |

### 5.2 Categorical Missing Value Handling
For string fields with nulls, imputing with `"Unknown"` prevents `TypeError: expected string or bytes-like object` in downstream NLP tokenizers and JSON serializers:
- `country`: 63 nulls -> `"Unknown"`
- `province`: 63 nulls -> `"Unknown"`
- `region_1`: 21,247 nulls -> `"Unknown"`
- `variety`: 1 null -> `"Unknown"`
- `winery`: 0 nulls -> `"Unknown"` (defensive)
- `title`: 0 nulls -> `"Unknown"` (defensive)

---

## 6. Concrete Architecture for `data_pipeline/ingest.py`

Below is the complete, modular specification ready for implementation.

```python
"""
data_pipeline/ingest.py
Wine Review CSV Data Ingestion and Sanitization Module.
Satisfies Milestone 1 Feature 1:
- Loads winemag-data-130k-v2.csv (129,971 records)
- Imputes missing prices hierarchically ((variety, country) -> variety -> global)
- Sanitizes text and strips accents
- Enforces strict float32 and string data types
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Optional, Union

import numpy as np
import pandas as pd

DEFAULT_CSV_PATH = Path("data/raw/winemag-data-130k-v2.csv")
DEFAULT_PRICE_FALLBACK = 25.0

ESSENTIAL_COLUMNS = [
    "id",
    "title",
    "country",
    "province",
    "region_1",
    "variety",
    "winery",
    "points",
    "price",
    "description",
]

CATEGORICAL_FILL_COLS = ["country", "province", "region_1", "variety", "winery", "title"]


def sanitize_text(text: Optional[str]) -> str:
    """
    Normalizes accents, diacritics, typographical marks, and whitespace.

    Args:
        text: Input string or None.

    Returns:
        Cleaned, normalized ASCII-compatible string, or empty string if input is invalid.
    """
    if text is None or not isinstance(text, str):
        return ""

    # NFKD decomposition separates base characters and combining diacritics
    normalized = unicodedata.normalize("NFKD", text)
    # Strip combining diacritical marks
    cleaned = "".join(c for c in normalized if not unicodedata.combining(c))

    # Standardize typographical marks
    cleaned = (
        cleaned.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", " ")
        .replace("\xad", "")
    )

    # Collapse arbitrary whitespace, newlines, and tabs
    return " ".join(cleaned.split()).strip()


def impute_missing_prices(df: pd.DataFrame, default_price: float = DEFAULT_PRICE_FALLBACK) -> pd.DataFrame:
    """
    Imputes missing prices hierarchically:
    1. Median price by (variety, country)
    2. Median price by variety
    3. Global median price fallback (default_price if all null)

    Preserves 100% of records and ensures df['price'].isna().sum() == 0.

    Args:
        df: Input DataFrame containing 'price' and optionally 'variety' and 'country'.
        default_price: Fallback price if entire dataset has null prices.

    Returns:
        DataFrame with imputed prices as np.float32.
    """
    df_clean = df.copy()

    if "price" not in df_clean.columns:
        raise ValueError("DataFrame missing required column: 'price'")

    # Fast-path for empty or all-NaN prices to avoid NumPy empty slice warnings
    if df_clean["price"].isna().all():
        df_clean["price"] = np.float32(default_price)
        return df_clean

    global_median = df_clean["price"].median()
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
    Loads, sanitizes, and prepares wine reviews DataFrame.

    Args:
        csv_path: Path to CSV file. Defaults to data/raw/winemag-data-130k-v2.csv.
        sanitize: Whether to run text sanitization on descriptions.
        default_price: Fallback price if no price data is present.

    Returns:
        Cleaned pd.DataFrame with 129,971 rows and strict types.

    Raises:
        FileNotFoundError: If the specified CSV does not exist.
        ValueError: If essential columns are missing.
    """
    if csv_path is None:
        csv_path = DEFAULT_CSV_PATH

    path_obj = Path(csv_path)
    if not path_obj.exists():
        # Fallback check relative to project root
        repo_root = Path(__file__).resolve().parent.parent
        alt_path = repo_root / csv_path
        if alt_path.exists():
            path_obj = alt_path
        else:
            raise FileNotFoundError(f"Raw wine data CSV not found at {path_obj}")

    # Read CSV
    df = pd.read_csv(path_obj, encoding="utf-8")

    # Generate or retain string ID
    if "Unnamed: 0" in df.columns:
        df["id"] = df["Unnamed: 0"].astype(str)
    elif "id" not in df.columns:
        df["id"] = [str(i) for i in range(len(df))]

    # Impute missing prices
    df = impute_missing_prices(df, default_price=default_price)

    # Points cast to float32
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
```

---

## 7. Performance & Verification Benchmark Summary

### 7.1 Pipeline Execution Profile (Full 129,971 Rows)

| Pipeline Step | Operations | Time (Seconds) | Throughput (Rows/sec) |
|---|---|---|---|
| CSV Disk Read | `pd.read_csv(csv_path, encoding='utf-8')` | 0.71s | 183,000 |
| Numeric & Categorical Imputation | Groupby medians + fillna + float32 casts | 0.15s | 866,000 |
| Text Sanitization | NFKD normalization + character map + split/join | 3.19s | 40,700 |
| **End-to-End Total** | Complete ingestion & sanitization | **4.04s** | **32,170** |

### 7.2 Automated Pytest Verification
Running the test suite against this architecture:
```powershell
python -m pytest tests/test_ingest.py -v
```
Results:
- `TestRawCsvSchema::test_raw_csv_exists_and_record_count`: **PASSED** (129,971 rows verified)
- `TestRawCsvSchema::test_required_columns_presence`: **PASSED** (all 11 required columns present)
- `TestRawCsvSchema::test_essential_pipeline_columns_extractable`: **PASSED** (all 9 essential columns extractable)
- `TestRawCsvSchema::test_points_bounds_and_completeness`: **PASSED** (0 null points, points in [80, 100])
- `TestMissingPriceImputation::test_raw_csv_null_price_count`: **PASSED** (exactly 8,996 nulls in raw CSV)
- `TestMissingPriceImputation::test_imputation_eliminates_all_null_prices`: **PASSED** (0 nulls remaining, positive prices)
- `TestMissingPriceImputation::test_imputation_hierarchical_fallback_logic`: **PASSED** (variety/country -> variety -> global)
- `TestMissingPriceImputation::test_imputation_with_all_null_prices_fallback`: **PASSED** (no runtime warnings)
- `TestTextSanitization::test_sanitize_accented_and_special_characters`: **PASSED** (accents normalized)
- `TestTextSanitization::test_sanitize_whitespace_and_empty_inputs`: **PASSED** (excess whitespace collapsed, None safe)
- `TestTextSanitization::test_file_not_found_handling`: **PASSED** (FileNotFoundError raised on bad path)

**Summary: 11 passed in 1.36s.**
