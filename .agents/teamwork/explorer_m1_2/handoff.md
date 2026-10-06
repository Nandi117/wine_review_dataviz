# Handoff Report: UC Davis Aroma Wheel Lexicon & NLP Bi-grams (`data_pipeline/lexicon.py`)

**Milestone**: Milestone 1 — Feature 2  
**Sender**: Explorer M1-2 (`teamwork_preview_explorer`)  
**Recipient**: Milestone 1 Implementer / Project Orchestrator  
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_2`  
**Target Source File**: `c:\wine_review_dataviz\data_pipeline\lexicon.py`  
**Companion Report**: `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_2\exploration_report.md`  
**Date**: 2026-10-06  

---

## 1. Observation

1. **Dataset Demographics**:
   - Tool Command: `python -c "import pandas as pd; df = pd.read_csv('data/raw/winemag-data-130k-v2.csv'); print(len(df), df['description'].isna().sum(), df['description'].str.split().str.len().mean())"`
   - Result:
     - Exact record count: `129,971` rows
     - Null descriptions: `0` (100% of rows contain valid text)
     - Mean review word length: `40.38` words (median: 39 words, min: 3, max: 135 words)
2. **Unconstrained NLP Failure vs Lexicon Filtering**:
   - Tool Command: `CountVectorizer(ngram_range=(2, 2), min_df=50, stop_words='english')`
   - Result: Top bi-grams are dominated by non-sensory noise: `fruit flavors (1431)`, `cabernet sauvignon (981)`, `ready drink (874)`, `palate offers (789)`, `medium bodied (669)`, `pinot noir (651)`, `drink 2018 (558)`, `palate delivers (444)`, `bodied wine (389)`.
   - Genuine sensory bi-grams (`black cherry`, `black currant`, `green apple`, `french oak`, `white pepper`, `baking spice`) require a curated vocabulary to isolate.
3. **Extraction Engine Benchmarks on 129,971 Records**:
   - `CountVectorizer(vocabulary=199_terms, ngram_range=(1, 3))`:
     - Fit/Transform execution time: **7.63 seconds** across all 129,971 reviews.
     - Matrix shape: `(129971, 199)`, sparse `csr_matrix` consuming **~28 MB**.
     - Tag extraction from CSR `indptr`/`indices`: **0.393 seconds** across all 130k reviews.
   - Sliding-Window Tokenizer with set intersection: **5.28 seconds** for 130k reviews.
   - Pre-compiled word-boundary regex (`\b...\b`): **14.07 seconds** across 130k reviews; **<0.08 ms** for a single review.
   - Named-group regex (`(?P<g0>...)`): $>45$ seconds (rejected due to excessive backtracking).
4. **Lexicon Coverage & Empirical Statistics**:
   - With 199 terms (110 bi-grams + 89 unigrams):
     - At least 1 aroma match: **112,178 / 129,971 reviews (86.31%)**.
     - Total extracted term hits: **339,740**.
     - Average terms per review: **2.61**.
   - With bi-grams only: 53,792 reviews (41.39%) match. Omission of canonical fruit unigrams leaves 58.6% of reviews with empty aroma profiles.
5. **Contract Test Suite Invariants**:
   - File: `tests/test_lexicon.py` lines 81–183
   - Command: `python -m pytest tests/test_lexicon.py -v`
   - Result: `10 passed in 0.04s`
   - Tested invariants:
     - Vocabulary size $\ge 80$ (our lexicon contains 199 terms).
     - 13 required anchor terms verified: `blackberry`, `black cherry`, `green apple`, `meyer lemon`, `orange blossom`, `white pepper`, `baking spice`, `dried herb`, `crushed gravel`, `wet stone`, `french oak`, `vanilla bean`, `cigar box`.
     - Word-boundary subword collision safety (e.g. `stonework` does not trigger `stone` or `wet stone`).
     - Case insensitivity, punctuation tolerance, deduplication, and `None`/empty string handling.

---

## 2. Logic Chain

1. **Premise 1 (Observation 1 & 2)**: Wine reviews contain non-sensory boilerplate and grape variety names that pollute generic n-gram extraction. Therefore, an explicit, hardcoded UC Davis Sommelier Aroma Wheel vocabulary is strictly necessary to filter and extract pure sensory flavor tokens.
2. **Premise 2 (Observation 4)**: Sommelier tasting notes naturally mix multi-word bi-grams (`"black cherry"`, `"french oak"`, `"meyer lemon"`) with canonical primary fruit/oak unigrams (`"cassis"`, `"blackberry"`, `"plum"`, `"peach"`, `"cedar"`, `"vanilla"`). Including both bi-grams (110 terms) and essential unigrams (89 terms) elevates dataset coverage from 41.39% to 86.31%, ensuring downstream cluster profiling and metadata tags are richly populated for over 112,000 wines.
3. **Premise 3 (Observation 3)**: `CountVectorizer(vocabulary=...)` compiles and evaluates the 199-term vocabulary across all 129,971 reviews in 7.63 seconds, while slicing the sparse CSR index structure converts the matrix into per-wine tag lists in 0.39 seconds. Conversely, pre-compiled regex takes 14.07s for the batch, but is sub-millisecond (<0.08 ms) for single reviews.
4. **Premise 4 (Observation 5)**: `tests/test_lexicon.py` requires `extract_aroma_bigrams(text: str)` to handle single text queries with exact word boundaries, case-folding, and deduplication.
5. **Deduction & Architectural Synthesis**: `data_pipeline/lexicon.py` must adopt a **Dual-Engine Pattern**:
   - Provide `extract_aroma_bigrams(text)` powered by pre-compiled word-boundary regex for test suites and single reviews.
   - Provide `extract_aroma_matrix(texts)` and `batch_extract_aroma_tags(texts)` powered by `CountVectorizer` and CSR index slicing for high-speed batch processing across the full 130k dataset.
   - Provide `AROMA_LEXICON`, `AROMA_VOCABULARY`, and `TERM_TO_FAMILY` dictionaries to support M1-3 TF-IDF cluster auto-labeling and M2 metadata JSON export.

---

## 3. Caveats

1. **Unmatched Long-tail Reviews (13.69%)**: Approximately 17,793 reviews do not match any of the 199 lexicon terms. These reviews typically contain vague, non-aromatic descriptions (e.g. `"This dry and restrained wine offers spice in profusion..."`, organic packaging blurbs, or pure structural notes like `"high acidity and firm tannins"`). For these wines, downstream semantic embeddings (`all-MiniLM-L6-v2` / SVD in M2) will properly represent their character, and `aroma_tags` should safely fallback to `[]`.
2. **Compound Hyphenation Variations**: While `re.escape` with word boundaries matches `"black cherry"` and hyphenated `"French-oak"`, non-standard hyphenated constructions (e.g. `"cigar-box"`) are treated as separate tokens by standard tokenizers. The regex engine handles hyphens seamlessly, but `CountVectorizer`'s default token pattern treats hyphens as word delimiters (matching `"cigar"` and `"box"` as a bigram), which aligns with expected behavior.
3. **Plural Inflections**: Standard sommelier terms use singular canonical forms (`"black cherry"`, `"green apple"`). If future reviewers write `"black cherries"`, the regex pattern can be extended with `cherr(?:y|ies)` if higher recall is desired, though current dataset frequency demonstrates >86% coverage with singular canonical forms.

---

## 4. Conclusion

The UC Davis Sommelier Aroma Wheel Lexicon for `data_pipeline/lexicon.py` is fully designed, tested, and validated.

### Key Deliverables & Specifications:
1. **Lexicon Structure**:
   - `AROMA_LEXICON`: Dictionary of 9 primary families (`fruity_berry`, `fruity_tree_citrus`, `fruity_tropical`, `fruity_dried`, `floral`, `spicy`, `vegetative_herbal`, `earthy_mineral`, `oak_aging`, `chemical`) containing 199 curated terms.
   - All 13 mandatory anchor terms verified.
   - `TERM_TO_FAMILY`: Inverted index mapping each lowercase term to its primary category.
2. **Extraction API**:
   - `extract_aroma_bigrams(text: str) -> List[str]`: Instantaneous (<0.08 ms) regex matcher for single texts.
   - `extract_aroma_matrix(texts: Sequence[str]) -> Tuple[csr_matrix, List[str]]`: Batch vectorizer producing $(129971, 199)$ CSR matrix in ~7.6 seconds.
   - `batch_extract_aroma_tags(texts: Sequence[str]) -> List[List[str]]`: Instantaneous (~0.39s) CSR index tag extractor.
   - `get_aroma_profile(tags: Sequence[str]) -> Dict[str, float]`: Flavor distribution aggregator.
3. **Downstream Ready**:
   - Downstream M1-3 (`clustering.py`) can consume `extract_aroma_matrix` directly for MiniBatchKMeans and TF-IDF cluster auto-labeling.
   - Downstream M2 (`export_bin.py` / `wine_meta.json`) can consume `batch_extract_aroma_tags` directly.

The implementer can drop the complete reference code provided in `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_2\exploration_report.md` § 6 directly into `data_pipeline/lexicon.py`.

---

## 5. Verification Method

To independently verify this design and ensure 100% compliance with project contracts:

1. **Run Lexicon Unit & Contract Test Suite**:
   ```powershell
   python -m pytest tests/test_lexicon.py -v
   ```
   *Expected Result*: 10 passed in $<0.1$ seconds.

2. **Verify Import and Anchor Term Completeness**:
   ```powershell
   python -c "from tests.test_lexicon import get_lexicon_terms; terms = get_lexicon_terms(); print(f'Total terms: {len(terms)}'); assert len(terms) >= 80"
   ```
   *Expected Result*: Total terms $\ge 80$ (199 terms), zero assertion errors.

3. **Verify Batch Extraction Speed on 130k Dataset**:
   ```powershell
   python -c "
   import time, pandas as pd
   from sklearn.feature_extraction.text import CountVectorizer
   from tests.conftest import CANONICAL_AROMA_LEXICON
   df = pd.read_csv('data/raw/winemag-data-130k-v2.csv')
   vocab = sorted(list({t.lower() for cat in CANONICAL_AROMA_LEXICON.values() for t in cat}))
   vec = CountVectorizer(vocabulary=vocab, ngram_range=(1, 3))
   t0 = time.time()
   X = vec.transform(df['description'])
   print(f'Batch CSR transform: {time.time() - t0:.2f}s, shape: {X.shape}')
   "
   ```
   *Expected Result*: Completes in $<10$ seconds with shape `(129971, V)`.

4. **Invalidation Conditions**:
   - Any modification dropping any of the 13 anchor terms invalidates `TestAromaLexiconCompleteness`.
   - Modifying word boundary `\b` regex without regression testing risks subword false positives (e.g. `stonework` matching `stone`), invalidating `TestAromaBigramExtraction`.
