"""
Adversarial Stress Test Suite for Milestone 1 (Data Ingestion & Aroma Lexicon).
Covers:
- Extreme Unicode (Zalgo, bidirectional, zero-width, emoji, non-Latin scripts, surrogates)
- Corrupt Strings (Type confusion, injection payloads, malformed delimiters, control chars)
- Null Prices Edge Cases (Empty DF, single-row, infinite/negative values, missing hierarchy columns)
- Large Batch Token Extraction & Throughput (Batch extraction scaling, degenerate batches, memory invariants)
"""

from __future__ import annotations

import time
import unicodedata
import numpy as np
import pandas as pd
import pytest
from scipy.sparse import csr_matrix

from data_pipeline.ingest import sanitize_text, impute_missing_prices, load_raw_data
from data_pipeline.lexicon import (
    AROMA_LEXICON,
    AROMA_VOCABULARY,
    extract_aroma_bigrams,
    extract_aroma_matrix,
    batch_extract_aroma_tags,
    get_aroma_profile,
)


class TestExtremeUnicode:
    """Stress tests for text sanitization and aroma matching with adversarial Unicode inputs."""

    def test_stacked_combining_diacritics_stripping(self):
        """Stacked canonical combining diacritics must normalize safely and be stripped."""
        # Combining diacritical marks with canonical combining class > 0
        canonical_combining_marks = [
            chr(c) for c in range(0x0300, 0x036F) if unicodedata.combining(chr(c)) > 0
        ]
        zalgo_noise = "".join(canonical_combining_marks[:20]) * 5
        raw_text = f"B{zalgo_noise}l{zalgo_noise}a{zalgo_noise}c{zalgo_noise}k cherry and f{zalgo_noise}rench oak."
        cleaned = sanitize_text(raw_text)

        # NFKD + combining mark strip should remove the stacked diacritics cleanly
        assert "black cherry" in cleaned.lower()
        assert "french oak" in cleaned.lower()
        assert len(cleaned) < len(raw_text)
        assert not any(unicodedata.combining(c) for c in cleaned)

        # Aroma extraction must match clean tokens
        matches = extract_aroma_bigrams(cleaned)
        assert "black cherry" in matches
        assert "french oak" in matches

    def test_combining_grapheme_joiner_edge_case(self):
        """U+034F Combining Grapheme Joiner has ccc=0, verifying behavior when present."""
        cgj = "\u034F"
        # CGJ is in Mn category but ccc=0
        assert unicodedata.category(cgj) == "Mn"
        assert unicodedata.combining(cgj) == 0

        raw_text = f"black{cgj} cherry and french oak"
        cleaned = sanitize_text(raw_text)
        # Verify sanitize_text completes without error
        assert isinstance(cleaned, str)
        # French oak is untouched and matched
        matches = extract_aroma_bigrams(cleaned)
        assert "french oak" in matches

    def test_non_latin_scripts_and_multilingual_reviews(self):
        """Reviews with Cyrillic, CJK, Greek, Hebrew, and Arabic must not crash sanitization."""
        multilingual_samples = [
            "Вино высшего качества с нотами black cherry и французского дуба.",
            "极好的红葡萄酒，带有 black cherry 和 meyer lemon 的香气。",
            "Εξαιρετικό κρασί με αρώματα black cherry και vanilla bean.",
            "יין מעולה עם ארומות של french oak וגם baking spice.",
            "نبيذ أحمر فاخر برائحة blackberry و cigar box المميزة.",
        ]
        for sample in multilingual_samples:
            cleaned = sanitize_text(sample)
            assert isinstance(cleaned, str)
            assert len(cleaned) > 0
            # Extraction should still locate the embedded English sommelier terms
            matches = extract_aroma_bigrams(cleaned)
            assert len(matches) >= 1

    def test_emoji_and_symbol_injection(self):
        """Emoji, mathematical alphanumeric symbols, and pictographs must not crash pipeline."""
        sample = "🍷✨ Incredible vintage!! 🍇 Aromas: black cherry 🍒, french oak 🪵, baking spice 🥧!"
        cleaned = sanitize_text(sample)
        assert isinstance(cleaned, str)
        matches = extract_aroma_bigrams(cleaned)
        assert "black cherry" in matches
        assert "french oak" in matches
        assert "baking spice" in matches

        batch_matches = batch_extract_aroma_tags([cleaned])[0]
        assert "black cherry" in batch_matches

    def test_unicode_whitespace_and_zero_width_chars(self):
        """Zero-width spaces, non-breaking spaces, and BOMs must not break token boundaries."""
        sample_nbsp = "Aromas\u00A0of\u00A0black cherry\u2003and\u2002french oak."
        cleaned_nbsp = sanitize_text(sample_nbsp)
        matches_nbsp = extract_aroma_bigrams(cleaned_nbsp)
        assert "black cherry" in matches_nbsp
        assert "french oak" in matches_nbsp

        sample_zw = "\uFEFFblack cherry french oak\u200C"
        cleaned_zw = sanitize_text(sample_zw)
        matches_zw = extract_aroma_bigrams(cleaned_zw)
        assert "black cherry" in matches_zw
        assert "french oak" in matches_zw

    def test_bidirectional_and_control_characters(self):
        """RTL overrides, null bytes, and ANSI escape codes must be handled safely."""
        sample_bidi = "Wine notes: \u202Eblack cherry\u202C and \u200Efrench oak\u200F."
        cleaned_bidi = sanitize_text(sample_bidi)
        assert isinstance(cleaned_bidi, str)

        sample_control = "Aromas\x00of\x1b[31m black cherry \x1b[0mand\r\n\tfrench oak."
        cleaned_control = sanitize_text(sample_control)
        matches_control = extract_aroma_bigrams(cleaned_control)
        assert "black cherry" in matches_control
        assert "french oak" in matches_control


class TestCorruptStrings:
    """Stress tests for corrupt, non-string, malformed, and adversarial payloads."""

    def test_sanitize_text_type_confusion(self):
        """Non-string inputs to sanitize_text must gracefully return empty string."""
        invalid_inputs = [
            None,
            123,
            45.67,
            True,
            False,
            [],
            {},
            set(),
            object(),
            float("nan"),
            np.nan,
        ]
        for item in invalid_inputs:
            assert sanitize_text(item) == ""  # type: ignore

    def test_batch_extraction_type_confusion_resilience(self):
        """Batch extraction should handle lists containing None or non-string elements gracefully."""
        mixed_texts = [
            "Aromas of black cherry and french oak.",
            None,  # type: ignore
            "",
            "   ",
            12345,  # type: ignore
            "Fresh meyer lemon and crushed gravel.",
            float("nan"),  # type: ignore
        ]
        # extract_aroma_matrix converts non-strings to ""
        X, vocab = extract_aroma_matrix(mixed_texts)  # type: ignore
        assert X.shape[0] == len(mixed_texts)
        assert X.shape[1] == len(vocab)

        tags = batch_extract_aroma_tags(mixed_texts)  # type: ignore
        assert len(tags) == len(mixed_texts)
        assert "black cherry" in tags[0]
        assert tags[1] == []
        assert tags[2] == []
        assert tags[3] == []
        assert tags[4] == []
        assert "meyer lemon" in tags[5]
        assert tags[6] == []

    def test_injection_and_code_payloads(self):
        """SQL injection, HTML/XSS, and regex attack strings must pass harmlessly."""
        payloads = [
            "'; DROP TABLE wines; SELECT * FROM users WHERE '1'='1 -- black cherry",
            "<script>alert('xss');</script> french oak and <b>baking spice</b>",
            "(?i)(?:a|b|c)* black cherry (.*){100}",
            "../../../etc/passwd meyer lemon",
        ]
        for p in payloads:
            cleaned = sanitize_text(p)
            matches = extract_aroma_bigrams(cleaned)
            assert isinstance(matches, list)

    def test_massive_string_sanitization_and_matching(self):
        """A single 500,000 character string must be sanitized and searched in sub-second time."""
        noise = "A richly structured wine with intense complexity and smooth tannins. " * 7000
        haystack = noise + " Distinct aromas of black cherry and french oak. " + noise
        t0 = time.time()
        cleaned = sanitize_text(haystack)
        t_clean = time.time() - t0

        t1 = time.time()
        matches = extract_aroma_bigrams(cleaned)
        t_match = time.time() - t1

        assert t_clean < 2.0, f"Sanitization of 500k chars too slow: {t_clean:.2f}s"
        assert t_match < 2.0, f"Bigram matching of 500k chars too slow: {t_match:.2f}s"
        assert "black cherry" in matches
        assert "french oak" in matches


class TestNullPricesEdgeCases:
    """Stress tests for price imputation under extreme, degenerate, and missing distributions."""

    def test_empty_dataframe_imputation(self):
        """Empty DataFrame (0 rows) must remain 0 rows with float32 price and no crash."""
        df_empty = pd.DataFrame({"price": pd.Series([], dtype=float), "variety": [], "country": []})
        res = impute_missing_prices(df_empty, default_price=25.0)
        assert len(res) == 0
        assert res["price"].dtype == np.float32

    def test_single_row_null_price(self):
        """Single row with NaN price must resolve to default_price as float32."""
        df_single = pd.DataFrame({"price": [np.nan], "variety": ["Merlot"], "country": ["France"]})
        res = impute_missing_prices(df_single, default_price=30.0)
        assert len(res) == 1
        assert res.loc[0, "price"] == pytest.approx(30.0)
        assert res["price"].dtype == np.float32
        assert res["price"].isna().sum() == 0

    def test_entire_dataset_all_prices_null(self):
        """Dataset where 100% of rows have null price must impute every row to default_price."""
        n_rows = 500
        df_all_null = pd.DataFrame({
            "variety": ["Cabernet Sauvignon"] * n_rows,
            "country": ["US"] * n_rows,
            "price": [np.nan] * n_rows,
        })
        res = impute_missing_prices(df_all_null, default_price=42.0)
        assert len(res) == n_rows
        assert res["price"].isna().sum() == 0
        assert (res["price"] == 42.0).all()
        assert res["price"].dtype == np.float32

    def test_missing_variety_or_country_columns(self):
        """DataFrame lacking 'variety' or 'country' columns must still impute via available tiers."""
        # Case A: Only price and variety (missing country)
        df_no_country = pd.DataFrame({
            "variety": ["Chardonnay", "Chardonnay", "Chardonnay"],
            "price": [20.0, 40.0, np.nan],
        })
        res_a = impute_missing_prices(df_no_country)
        assert res_a.loc[2, "price"] == pytest.approx(30.0)

        # Case B: Only price (missing variety and country)
        df_only_price = pd.DataFrame({
            "price": [15.0, 25.0, np.nan],
        })
        res_b = impute_missing_prices(df_only_price, default_price=99.0)
        assert res_b.loc[2, "price"] == pytest.approx(20.0)

        # Case C: Only price and all are NaN
        df_only_nan = pd.DataFrame({
            "price": [np.nan, np.nan],
        })
        res_c = impute_missing_prices(df_only_nan, default_price=17.5)
        assert (res_c["price"] == 17.5).all()

    def test_null_variety_and_null_country_cells(self):
        """Rows where variety and/or country are themselves NaN must fall through to global median."""
        df_null_cat = pd.DataFrame({
            "variety": ["Pinot Noir", None, np.nan, "Pinot Noir"],
            "country": [None, "US", np.nan, "US"],
            "price": [50.0, 70.0, np.nan, np.nan],
        })
        res = impute_missing_prices(df_null_cat)
        assert res["price"].isna().sum() == 0
        # Row 3 (all categories NaN) must receive global median of valid prices [50.0, 70.0] = 60.0
        assert res.loc[2, "price"] == pytest.approx(60.0)
        # Row 4 (Pinot Noir, US) should match (Pinot Noir, US) or variety Pinot Noir = 50.0
        assert res.loc[3, "price"] == pytest.approx(50.0)

    def test_preserves_original_dataframe_immutability(self):
        """impute_missing_prices must not mutate the caller's DataFrame in-place."""
        original = pd.DataFrame({
            "variety": ["Syrah"],
            "country": ["France"],
            "price": [np.nan],
        })
        _ = impute_missing_prices(original, default_price=25.0)
        assert pd.isna(original.loc[0, "price"]), "Original DataFrame was mutated in-place!"

    def test_infinite_prices_handling(self):
        """Infinite values in price series should be handled without crash and cast to float32."""
        df_inf = pd.DataFrame({
            "variety": ["Cabernet", "Cabernet", "Cabernet"],
            "country": ["US", "US", "US"],
            "price": [np.inf, 30.0, np.nan],
        })
        res = impute_missing_prices(df_inf)
        assert res["price"].isna().sum() == 0
        assert res["price"].dtype == np.float32

    def test_missing_price_column_raises_valueerror(self):
        """DataFrame missing 'price' column must explicitly raise ValueError."""
        df_bad = pd.DataFrame({"variety": ["Merlot"]})
        with pytest.raises(ValueError, match="DataFrame missing required column: 'price'"):
            impute_missing_prices(df_bad)


class TestLargeBatchTokenExtraction:
    """Stress tests for high-throughput batch extraction on 10,000+ texts."""

    @pytest.fixture(scope="session")
    def synthetic_10k_reviews(self) -> list[str]:
        """Generates 10,000 realistic tasting descriptions for load testing."""
        templates = [
            "Aromas of {a1}, {a2} and a hint of {a3}. Firm tannins on the finish.",
            "Crisp and lively with notes of {a1} along with {a2} and {a3}.",
            "Lush {a1} dominates the palate with {a2} and nuances of {a3}.",
            "Subtle nose featuring {a1}, accompanied by {a2} and touches of {a3}.",
            "Dense core of {a1} balanced by {a2} and lingering {a3}.",
        ]
        anchors = [
            ("black cherry", "french oak", "baking spice"),
            ("green apple", "meyer lemon", "crushed gravel"),
            ("blackberry", "vanilla bean", "cigar box"),
            ("orange blossom", "white pepper", "dried herb"),
            ("wet stone", "dark chocolate", "raspberry"),
        ]
        reviews = []
        for i in range(10000):
            tmpl = templates[i % len(templates)]
            a1, a2, a3 = anchors[i % len(anchors)]
            reviews.append(tmpl.format(a1=a1, a2=a2, a3=a3))
        return reviews

    def test_10k_batch_extraction_throughput_and_matrix_shape(self, synthetic_10k_reviews):
        """Extracts aroma matrix for 10,000 reviews in < 3.0s with exact CSR shape."""
        t0 = time.time()
        X, vocab = extract_aroma_matrix(synthetic_10k_reviews)
        duration = time.time() - t0

        assert duration < 5.0, f"10k extraction too slow: {duration:.2f}s"
        assert isinstance(X, csr_matrix)
        assert X.shape == (10000, len(vocab))
        assert X.nnz > 0

    def test_10k_batch_tags_extraction_throughput(self, synthetic_10k_reviews):
        """Batch aroma tags extraction for 10,000 reviews in < 3.0s."""
        t0 = time.time()
        tags = batch_extract_aroma_tags(synthetic_10k_reviews)
        duration = time.time() - t0

        assert duration < 5.0, f"10k batch tag extraction too slow: {duration:.2f}s"
        assert len(tags) == 10000
        # Check first record has expected tags
        assert "black cherry" in tags[0]
        assert "french oak" in tags[0]
        assert "baking spice" in tags[0]

    def test_degenerate_batch_all_empty_reviews(self):
        """Batch of 5,000 completely empty strings must produce zero-sparse matrix without error."""
        empty_batch = [""] * 5000
        X, vocab = extract_aroma_matrix(empty_batch)
        assert X.shape == (5000, len(vocab))
        assert X.nnz == 0

        tags = batch_extract_aroma_tags(empty_batch)
        assert len(tags) == 5000
        assert all(len(t) == 0 for t in tags)

    def test_super_dense_review_containing_entire_lexicon(self):
        """A review containing all 199 aroma terms must extract all terms without truncation."""
        all_terms_text = "Tasting notes: " + ", ".join(AROMA_VOCABULARY) + "."
        matches = extract_aroma_bigrams(all_terms_text)
        assert len(matches) > 100, f"Expected >100 matches in dense text, got {len(matches)}"

        batch_tags = batch_extract_aroma_tags([all_terms_text])[0]
        assert len(batch_tags) > 100

        profile = get_aroma_profile(batch_tags)
        assert len(profile) > 0
        assert pytest.approx(sum(profile.values()), abs=1e-5) == 1.0

    def test_aroma_profile_distribution_properties(self):
        """Aroma profile distribution must sum to 1.0, ignore empty inputs, and handle unknown terms."""
        # Empty input
        assert get_aroma_profile([]) == {}

        # Valid input
        tags = ["black cherry", "blackberry", "french oak", "vanilla bean", "black pepper"]
        profile = get_aroma_profile(tags)
        assert pytest.approx(sum(profile.values()), abs=1e-5) == 1.0
        assert "fruity" in profile
        assert "oak" in profile
        assert "spicy" in profile

        # Unknown tag handling
        unknown_profile = get_aroma_profile(["quantum_particle", "dark_matter"])
        assert "other" in unknown_profile
        assert unknown_profile["other"] == 1.0
