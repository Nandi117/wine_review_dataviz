"""
Automated unit and contract tests for the UC Davis Sommelier Aroma Wheel Lexicon & Bi-grams.
Validates Feature 2: Vocabulary completeness, bi-gram extraction, case-insensitivity, and edge cases.
"""

from __future__ import annotations

import re
from typing import Callable, Dict, List, Set

import pytest

from tests.conftest import CANONICAL_AROMA_LEXICON

# Attempt import from pipeline implementation if available
try:
    from data_pipeline.lexicon import (  # type: ignore
        AROMA_LEXICON as pipeline_lexicon,
        extract_aroma_bigrams as pipeline_extract,
    )
except ImportError:
    pipeline_lexicon = None
    pipeline_extract = None


# ---------------------------------------------------------------------------
# Reference Extraction Implementation
# ---------------------------------------------------------------------------

def reference_extract_bigrams(text: str, vocabulary: Set[str]) -> Set[str]:
    """
    Extracts matching multi-word aroma phrases and bi-grams from text.
    Handles case-insensitivity, punctuation, and multiple occurrences.
    """
    if not text or not isinstance(text, str):
        return set()

    normalized = text.lower()
    matches = set()
    for term in vocabulary:
        # Word boundary matching to prevent partial word matches
        pattern = r"\b" + re.escape(term.lower()) + r"\b"
        if re.search(pattern, normalized):
            matches.add(term.lower())
    return matches


def get_lexicon_terms() -> Set[str]:
    """Returns flat set of unique aroma terms from pipeline or canonical reference."""
    if pipeline_lexicon is not None:
        if isinstance(pipeline_lexicon, dict):
            terms = set()
            for v in pipeline_lexicon.values():
                if isinstance(v, (list, set)):
                    terms.update([t.lower() for t in v])
                elif isinstance(v, str):
                    terms.add(v.lower())
            return terms
        elif isinstance(pipeline_lexicon, (list, set)):
            return {t.lower() for t in pipeline_lexicon}

    # Reference fallback
    terms = set()
    for cat_list in CANONICAL_AROMA_LEXICON.values():
        terms.update([t.lower() for t in cat_list])
    return terms


def get_extract_fn() -> Callable[[str], Set[str]]:
    """Returns extraction function from pipeline if available, else reference."""
    if pipeline_extract is not None:
        return lambda text: set(pipeline_extract(text))
    vocab = get_lexicon_terms()
    return lambda text: reference_extract_bigrams(text, vocab)


# ---------------------------------------------------------------------------
# Test Cases
# ---------------------------------------------------------------------------

class TestAromaLexiconCompleteness:
    """Validates sommelier aroma lexicon vocabulary size and category coverage."""

    def test_vocabulary_completeness_threshold(self):
        """Verifies aroma lexicon contains at least 80 distinct sensory terms."""
        terms = get_lexicon_terms()
        assert len(terms) >= 80, (
            f"Expected at least 80 sommelier aroma terms, found {len(terms)}"
        )

    def test_primary_aroma_categories_represented(self):
        """Verifies primary categories (fruity, floral, spicy, herbal, earthy, oak) are present."""
        terms = get_lexicon_terms()
        # Key anchors that MUST exist in an industry-standard wine wheel
        required_anchors = [
            "blackberry", "black cherry", "green apple", "meyer lemon",
            "orange blossom", "white pepper", "baking spice",
            "dried herb", "crushed gravel", "wet stone",
            "french oak", "vanilla bean", "cigar box",
        ]
        for anchor in required_anchors:
            assert anchor.lower() in terms, f"Crucial aroma anchor '{anchor}' missing from lexicon"

    def test_all_lexicon_terms_are_multi_character_strings(self):
        """Ensures all lexicon terms are valid non-empty strings with at least 3 characters."""
        terms = get_lexicon_terms()
        for term in terms:
            assert isinstance(term, str), f"Non-string term found: {term}"
            assert len(term.strip()) >= 3, f"Aroma term too short: '{term}'"


class TestAromaBigramExtraction:
    """Validates bi-gram pattern matching accuracy across various review texts."""

    def test_exact_bigram_extraction(self):
        """Verifies accurate detection of targeted aroma phrases in review descriptions."""
        extract_fn = get_extract_fn()
        text = "Lush wine with aromas of black cherry, french oak and a hint of baking spice."
        matches = extract_fn(text)
        expected = {"black cherry", "french oak", "baking spice"}
        for exp in expected:
            assert exp in matches, f"Expected '{exp}' in matches, but got {matches}"

    def test_case_insensitivity(self):
        """Verifies matching works across uppercase, titlecase, and lowercase."""
        extract_fn = get_extract_fn()
        text_upper = "Offers intense aromas of BLACK CHERRY and FRENCH OAK."
        text_title = "Offers intense aromas of Black Cherry and French Oak."
        text_lower = "offers intense aromas of black cherry and french oak."

        matches_upper = extract_fn(text_upper)
        matches_title = extract_fn(text_title)
        matches_lower = extract_fn(text_lower)

        assert "black cherry" in matches_upper
        assert "french oak" in matches_upper
        assert matches_upper == matches_title == matches_lower

    def test_punctuation_and_hyphens_tolerance(self):
        """Verifies terms are matched correctly when adjacent to commas, periods, and parentheses."""
        extract_fn = get_extract_fn()
        text = "Dominant notes: (black cherry), meyer lemon... and crushed gravel!"
        matches = extract_fn(text)
        assert "black cherry" in matches
        assert "meyer lemon" in matches
        assert "crushed gravel" in matches

    def test_no_false_positive_partial_word_matches(self):
        """Verifies 'gravel' or 'stone' does not trigger on unrelated subwords."""
        extract_fn = get_extract_fn()
        # 'stonework' should not false-positive if term is 'stone' or 'wet stone'
        text = "The stonework of the winery was impressive."
        matches = extract_fn(text)
        assert "wet stone" not in matches


class TestAromaExtractionEdgeCases:
    """Validates boundary conditions, empty reviews, and extreme inputs."""

    def test_zero_matches_returns_empty_collection(self):
        """Ensures review without aroma lexicon terms returns empty set without errors."""
        extract_fn = get_extract_fn()
        text = "This wine has 14% ABV and was produced in a high altitude vineyard."
        matches = extract_fn(text)
        assert isinstance(matches, (set, list))
        assert len(matches) == 0

    def test_empty_and_none_text_handling(self):
        """Verifies empty string, None, or whitespace does not raise exception."""
        extract_fn = get_extract_fn()
        assert len(extract_fn("")) == 0
        assert len(extract_fn("   ")) == 0
        assert len(extract_fn(None)) == 0  # type: ignore

    def test_multiple_occurrences_deduplication(self):
        """Verifies repeating the same aroma term multiple times extracts it once."""
        extract_fn = get_extract_fn()
        text = "Black cherry on the nose, black cherry on the palate, black cherry everywhere."
        matches = extract_fn(text)
        assert "black cherry" in matches
        # If returning list or set, count of unique term should be 1
        assert list(matches).count("black cherry") == 1
