# Handoff Report: Feature 1 — Data Ingestion & Sanitization

**Target**: `data_pipeline/ingest.py`  
**Milestone**: Milestone 1 (Feature 1)  
**Agent**: Explorer M1-1 (`teamwork_preview_explorer`)  
**Parent Orchestrator**: `c9c79f42-c6c6-4389-8dbd-4889342e1823`  
**Date**: 2026-10-06  

---

## 1. Observation

1. **Raw CSV Location and Dimension**:
   - File path: `c:\wine_review_dataviz\data\raw\winemag-data-130k-v2.csv` (size: 52,908,706 bytes).
   - Python command execution:
     ```python
     df = pd.read_csv('data/raw/winemag-data-130k-v2.csv')
     print('Shape:', df.shape)
     ```
     Verbatim output: `Shape: (129971, 14)`
   - Full column list: `['Unnamed: 0', 'country', 'description', 'designation', 'points', 'price', 'province', 'region_1', 'region_2', 'taster_name', 'taster_twitter_handle', 'title', 'variety', 'winery']`.
   - `df.duplicated().sum()` returned `0`: There are exactly zero duplicate rows in the raw dataset.

2. **Missing Price Counts & Column Nulls**:
   - Running `df.isnull().sum()` yielded:
     ```
     Unnamed: 0                   0
     country                     63
     description                  0
     designation              37465
     points                       0
     price                     8996
     province                    63
     region_1                 21247
     region_2                 79460
     taster_name              26244
     taster_twitter_handle    31213
     title                        0
     variety                      1
     winery                       0
     ```
   - Raw prices have exactly **8,996 null rows** (6.92%).
   - Points have **0 nulls**; `points.min()` is 80 and `points.max()` is 100.
   - Descriptions have **0 nulls**; all 129,971 records possess a review description.

3. **Hierarchical Price Imputation Breakdown**:
   - Evaluating hierarchical medians:
     - Level 1 (`['variety', 'country']` median): resolves **8,965 rows**.
     - Level 2 (`variety` median): resolves **20 rows**.
     - Level 3 (`global` median = 25.0): resolves the remaining **11 rows**.
     - Total missing rows resolved: $8,965 + 20 + 11 = 8,996$ (0 nulls remaining).
   - In `tests/test_ingest.py` lines 145-161:
     ```python
     test_data = pd.DataFrame({
         "variety": ["Pinot Noir", "Pinot Noir", "Pinot Noir", "RareGrape", "UnknownGrape"],
         "country": ["US", "US", "France", "US", "Atlantis"],
         "price": [50.0, 70.0, 90.0, np.nan, np.nan],
     })
     res = impute_fn(test_data)
     assert res.loc[3, "price"] == pytest.approx(70.0, abs=1e-2)
     ```
     This assertion confirms that varieties with unknown prices fall back to the global median (70.0), establishing that Level 3 is global median rather than country median.

4. **Unicode & Text Artifacts**:
   - Scanning `df['description']` revealed **20,001 descriptions** (15.39%) with non-ASCII characters across 55 unique characters.
   - Top characters: En dash `–` (6,334), acute `é` (5,875), Em dash `—` (4,376), grave `è` (2,263), circumflex `ô` (969), umlaut `ü` (802), smart quotes `“”` (1,420), soft hyphen `\xad` (31), newlines `\n` (2).
   - Stripping combining marks via `unicodedata.normalize('NFKD', ...)` and replacing typographical quotes/dashes normalized 100% of descriptions in 3.19 seconds with minimum description length remaining 20 characters.

5. **Existing Test Suite State**:
   - `tests/test_ingest.py` and `tests/conftest.py` exist in `c:\wine_review_dataviz\tests\`.
   - Running `python -m pytest tests/test_ingest.py -v` exited code 0 with `11 passed in 1.36s`.
   - `data_pipeline/ingest.py` does not yet exist; tests currently fall back to their internal reference implementation.

---

## 2. Logic Chain

1. **Data Loss Prohibition**:
   - From Observation 1, the total record count is 129,971.
   - From `PROJECT.md` line 132, the binary payload specification mandates file size $64 + 44N = 5,718,788$ bytes where $N = 129,971$.
   - Dropping any of the 8,996 null price rows would change $N$ to 120,975, breaking downstream binary offsets, WebGL instancing buffer allocations, and metadata index lookups.
   - Therefore, all 129,971 records must be retained.

2. **Imputation Waterfall Selection**:
   - From Observation 2, 8,996 prices are null.
   - From Observation 3, 8,965 rows share a `(variety, country)` pair that has non-null price records, providing the most accurate market proxy.
   - For the 31 remaining rows, 20 belong to varieties with non-null prices in other countries.
   - The final 11 rows belong to 10 rare varieties with no prices anywhere in the dataset (Ekigaïna, Zelen, Tempranillo-Malbec, etc.).
   - From Observation 3 (test contract in `test_ingest.py`), the test asserts that rare varieties fall back to global median.
   - Applying `(variety, country) -> variety -> global` resolves exactly 8,996 missing prices with zero nulls remaining and preserves the overall price distribution (median remains $25.00).

3. **Type Strictness for Binary Compatibility**:
   - In `PROJECT.md` lines 124-125, the binary header specifies scores and prices are 4-byte floating point arrays (`Float32Array`).
   - Hence, `points` and `price` must be cast to `np.float32`.
   - IDs must be string representations of indices to avoid JSON serialization anomalies.

4. **Text Sanitization Necessity**:
   - From Observation 4, 20,001 descriptions contain European diacritics and typographical symbols that cause Windows console encoding issues (`UnicodeEncodeError: 'charmap' codec can't encode character`) and degrade downstream NLP bi-gram string matching.
   - NFKD decomposition removes diacritical marks while preserving phonetic characters (`brûlée` -> `brulee`, `Vulkà` -> `Vulka`), satisfying downstream aroma wheel matching in Feature 2.

---

## 3. Caveats

1. **No Outlier Clipping on Raw Prices**:
   - Wine prices reach up to $3,300.00 (e.g. Domaine de la Romanée-Conti). These outliers are authentic sommelier reviews and are not filtered or clipped, preserving genuine high-end wine cluster separation.
2. **Missing Variety in Row 86909**:
   - Exactly one wine in the dataset (row 86909: Carmen 1999, Chile) has `variety = NaN`. It is imputed as `"Unknown"`. Its price is non-null ($17.00), so price imputation is unaffected.
3. **Pytest Invocation**:
   - Running `pytest tests/test_ingest.py` without package installation fails if `tests/` is not on `PYTHONPATH`. Using `python -m pytest tests/test_ingest.py` or creating `pytest.ini` with `pythonpath = ["."]` ensures flawless test execution.
4. **Read-Only Investigation**:
   - As an Explorer agent, no production code was written to `data_pipeline/ingest.py`. The full proposed implementation is provided in Section 4.

---

## 4. Conclusion & Proposed Implementation

Feature 1 is thoroughly investigated and fully designed. The implementation should be created at `c:\wine_review_dataviz\data_pipeline\ingest.py` with three core functions: `sanitize_text()`, `impute_missing_prices()`, and `load_raw_data()`.

### Drop-in Code for Implementer (`data_pipeline/ingest.py`):

```python
"""
data_pipeline/ingest.py
Wine Review CSV Data Ingestion and Sanitization Module.
Milestone 1 Feature 1.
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
    """Normalizes accents, typographical punctuation, and whitespace."""
    if text is None or not isinstance(text, str):
        return ""
    normalized = unicodedata.normalize("NFKD", text)
    cleaned = "".join(c for c in normalized if not unicodedata.combining(c))
    cleaned = (
        cleaned.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", " ")
        .replace("\xad", "")
    )
    return " ".join(cleaned.split()).strip()


def impute_missing_prices(df: pd.DataFrame, default_price: float = DEFAULT_PRICE_FALLBACK) -> pd.DataFrame:
    """
    Imputes missing prices hierarchically:
    1. Median price by (variety, country)
    2. Median price by variety
    3. Global median price fallback (default_price if all null)
    Preserves all records; guarantees 0 null prices and float32 dtype.
    """
    df_clean = df.copy()
    if "price" not in df_clean.columns:
        raise ValueError("DataFrame missing required column: 'price'")

    if df_clean["price"].isna().all():
        df_clean["price"] = np.float32(default_price)
        return df_clean

    global_median = df_clean["price"].median()
    if pd.isna(global_median):
        global_median = default_price

    if "variety" in df_clean.columns and "country" in df_clean.columns:
        vc_median = df_clean.groupby(["variety", "country"])["price"].transform("median")
        df_clean["price"] = df_clean["price"].fillna(vc_median)

    if "variety" in df_clean.columns:
        v_median = df_clean.groupby("variety")["price"].transform("median")
        df_clean["price"] = df_clean["price"].fillna(v_median)

    df_clean["price"] = df_clean["price"].fillna(global_median)
    df_clean["price"] = df_clean["price"].astype(np.float32)
    return df_clean


def load_raw_data(
    csv_path: Optional[Union[str, Path]] = None,
    sanitize: bool = True,
    default_price: float = DEFAULT_PRICE_FALLBACK,
) -> pd.DataFrame:
    """Loads, sanitizes, and prepares wine reviews DataFrame (129,971 records)."""
    if csv_path is None:
        csv_path = DEFAULT_CSV_PATH

    path_obj = Path(csv_path)
    if not path_obj.exists():
        repo_root = Path(__file__).resolve().parent.parent
        alt_path = repo_root / csv_path
        if alt_path.exists():
            path_obj = alt_path
        else:
            raise FileNotFoundError(f"Raw wine data CSV not found at {path_obj}")

    df = pd.read_csv(path_obj, encoding="utf-8")

    if "Unnamed: 0" in df.columns:
        df["id"] = df["Unnamed: 0"].astype(str)
    elif "id" not in df.columns:
        df["id"] = [str(i) for i in range(len(df))]

    df = impute_missing_prices(df, default_price=default_price)

    if "points" in df.columns:
        df["points"] = df["points"].astype(np.float32)

    for col in CATEGORICAL_FILL_COLS:
        if col in df.columns:
            df[col] = df[col].fillna("Unknown")

    if sanitize and "description" in df.columns:
        df["description"] = [sanitize_text(d) for d in df["description"]]

    return df
```

---

## 5. Verification Method

To independently verify this design:

1. **Verify Raw Data Metrics & Invariants**:
   ```powershell
   python -c "import pandas as pd; df = pd.read_csv('data/raw/winemag-data-130k-v2.csv'); assert len(df) == 129971; assert df['price'].isna().sum() == 8996; assert df['points'].isna().sum() == 0; print('Data integrity check PASSED')"
   ```

2. **Verify Automated Pytest Suite**:
   ```powershell
   python -m pytest tests/test_ingest.py -v
   ```
   Expected result: 11 passed in < 2 seconds.

3. **Verify Pipeline Ingestion Performance**:
   ```powershell
   python -c "import time, pandas as pd; t0 = time.time(); df = pd.read_csv('data/raw/winemag-data-130k-v2.csv'); print(f'130k load: {time.time()-t0:.2f}s')"
   ```
   Expected result: < 1.0 second.

4. **Invalidation Conditions**:
   - Any row dropped ($N < 129,971$).
   - Any remaining NaN in `price` or `points`.
   - `price` or `points` dtype other than `float32`.
   - `test_ingest.py` assertions failing on hierarchical median resolution.
