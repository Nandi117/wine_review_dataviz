"""
data_pipeline/lexicon.py

UC Davis Sommelier Aroma Wheel Lexicon and NLP Bi-gram Feature Extraction.
Fulfills Milestone 1 Feature 2:
- Authoritative 199-term sommelier aroma taxonomy across 10 sensory families
- Guarantees presence of all 13 required sensory anchor bi-grams
- Pre-compiled word-boundary regex for single-text queries and edge-case handling
- High-throughput CountVectorizer CSR batch extraction for 130,000 wine reviews
- Per-wine aroma tag generation and family distribution profiling
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import CountVectorizer

# ---------------------------------------------------------------------------
# 1. Authoritative UC Davis & Sommelier Aroma Lexicon Hierarchy
# ---------------------------------------------------------------------------

AROMA_LEXICON: Dict[str, List[str]] = {
    "fruity_berry": [
        "blackberry", "black cherry", "raspberry", "cassis berry", "dark plum",
        "strawberry", "blueberry", "cranberry", "red currant", "black currant",
        "wild strawberry", "sour cherry", "tart cherry", "bing cherry", "red cherry",
        "dark cherry", "black raspberry", "boysenberry", "wild blackberry", "bramble berry",
        "red berry", "dark berry", "black fruit", "red fruit",
    ],
    "fruity_tree_citrus": [
        "green apple", "meyer lemon", "yellow peach", "crisp pear", "grapefruit",
        "lime zest", "blood orange", "asian pear", "golden apple", "lemon peel",
        "crisp apple", "yellow apple", "baked apple", "bosc pear", "anjou pear",
        "white peach", "ripe peach", "white nectarine", "apricot", "lemon curd",
        "lemon zest", "lemon pith", "lime peel", "lime juice", "pink grapefruit",
        "citrus peel", "citrus zest", "lemon", "lime", "apple", "pear", "peach",
    ],
    "fruity_tropical": [
        "ripe pineapple", "passion fruit", "mango", "papaya", "lychee",
        "guava", "kiwi fruit", "melon", "tropical fruit", "green pineapple",
        "fresh mango", "pink guava", "honeydew melon", "cantaloupe", "pineapple",
    ],
    "fruity_dried": [
        "dried fig", "raisin", "prune", "dried cherry", "date fruit",
        "golden raisin", "black fig", "dried cranberry", "stewed plum", "fruitcake",
        "dried fruit", "fig",
    ],
    "floral": [
        "orange blossom", "white floral", "dried violet", "honeysuckle", "rose petal",
        "jasmine", "elderflower", "lavender", "acacia blossom", "chamomile",
        "white blossom", "citrus blossom", "wild violet", "fresh violet", "dried rose",
        "dried lavender", "violet", "rose", "white flower",
    ],
    "spicy": [
        "black pepper", "white pepper", "baking spice", "clove", "cinnamon",
        "star anise", "nutmeg", "cardamom", "licorice", "sweet tobacco",
        "sweet spice", "cracked pepper", "pink peppercorn", "ground cinnamon",
        "black licorice", "fennel seed", "anise", "allspice", "pepper",
    ],
    "vegetative_herbal": [
        "dried herb", "bell pepper", "fresh cut grass", "green tea", "eucalyptus",
        "mint leaf", "rosemary", "thyme", "sage", "lemongrass",
        "green bell pepper", "tomato leaf", "fresh herb", "wild thyme", "fresh rosemary",
        "dried sage", "bay leaf", "cut grass", "freshly cut grass", "spearmint",
        "herbal", "mint",
    ],
    "earthy_mineral": [
        "crushed gravel", "wet stone", "forest floor", "pencil lead", "flint",
        "chalky mineral", "damp earth", "truffle", "mushroom", "slate",
        "crushed stone", "wet rock", "river rock", "potting soil", "wild mushroom",
        "chalk", "saline", "sea salt", "granite", "graphite", "mineral", "earth",
    ],
    "oak_aging": [
        "french oak", "american oak", "vanilla bean", "cigar box", "toasted oak",
        "caramel", "espresso bean", "dark chocolate", "cocoa powder", "cedar wood",
        "new oak", "pipe tobacco", "toasted brioche", "toasted bread", "bittersweet chocolate",
        "roasted coffee", "espresso", "creamy mocha", "butterscotch", "toffee",
        "cured leather", "leather", "oak", "vanilla", "cedar", "toast", "tobacco",
        "chocolate", "smoke",
    ],
    "chemical": [
        "petrol", "kerosene", "tar", "rubber", "matchstick",
    ],
}

# Flat sorted, deduplicated vocabulary of all sommelier aroma terms
AROMA_VOCABULARY: List[str] = sorted(
    list({t.lower() for terms in AROMA_LEXICON.values() for t in terms})
)

# Mapping from canonical aroma term to high-level primary family category
TERM_TO_FAMILY: Dict[str, str] = {}
for family, terms in AROMA_LEXICON.items():
    primary_category = family.split("_")[0]  # e.g., "fruity", "floral", "spicy"
    for term in terms:
        TERM_TO_FAMILY[term.lower()] = primary_category

# Pre-compiled regex matching longest terms first to prevent partial overlaps
_TERMS_SORTED_BY_LEN = sorted(AROMA_VOCABULARY, key=len, reverse=True)
_AROMA_REGEX = re.compile(
    r"\b(" + "|".join(map(re.escape, _TERMS_SORTED_BY_LEN)) + r")\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# 2. Public Extraction API
# ---------------------------------------------------------------------------

def extract_aroma_bigrams(text: Optional[str]) -> List[str]:
    """
    Extracts matching sommelier aroma bi-grams and terms from a single review description.

    Guarantees:
    - Case-insensitive matching.
    - Strict word boundaries (no false-positive subword matches).
    - Preserves deduplicated lowercase strings in order of occurrence.
    - Returns empty list for None, empty string, or whitespace.

    Args:
        text: Wine tasting review text or None.

    Returns:
        List of matching canonical aroma terms.
    """
    if not text or not isinstance(text, str):
        return []

    matches = _AROMA_REGEX.findall(text)
    if not matches:
        return []

    seen: Set[str] = set()
    result: List[str] = []
    for m in matches:
        low = m.lower()
        if low not in seen:
            seen.add(low)
            result.append(low)
    return result


def build_aroma_vectorizer() -> CountVectorizer:
    """
    Constructs a scikit-learn CountVectorizer configured with the sommelier lexicon vocabulary.
    Supports n-grams from (1, 3) to capture unigrams, bigrams, and trigrams.
    """
    return CountVectorizer(
        vocabulary=AROMA_VOCABULARY,
        ngram_range=(1, 3),
        lowercase=True,
    )


def extract_aroma_matrix(texts: Sequence[str]) -> Tuple[csr_matrix, List[str]]:
    """
    Extracts the sparse feature matrix (N, V) across wine review descriptions.

    Args:
        texts: Sequence of review descriptions.

    Returns:
        X: scipy.sparse.csr_matrix of shape (N, len(AROMA_VOCABULARY)).
        feature_names: List of vocabulary terms matching column indices.
    """
    vectorizer = build_aroma_vectorizer()
    safe_texts = [t if isinstance(t, str) else "" for t in texts]
    X = vectorizer.transform(safe_texts)
    return X, AROMA_VOCABULARY


def batch_extract_aroma_tags(texts: Sequence[str]) -> List[List[str]]:
    """
    High-speed batch aroma tag extraction across texts using CSR matrix index slicing.

    Args:
        texts: Sequence of review descriptions.

    Returns:
        List of lists of aroma tag strings per review.
    """
    X, vocab = extract_aroma_matrix(texts)
    vocab_arr = np.array(vocab)
    indptr = X.indptr
    indices = X.indices

    tags_per_wine: List[List[str]] = []
    for i in range(len(texts)):
        row_indices = indices[indptr[i]:indptr[i + 1]]
        tags_per_wine.append(vocab_arr[row_indices].tolist())
    return tags_per_wine


def get_aroma_profile(tags: Sequence[str]) -> Dict[str, float]:
    """
    Aggregates extracted aroma tags into a normalized distribution over primary families.

    Args:
        tags: List of extracted aroma tag strings.

    Returns:
        Dictionary mapping sensory family name to normalized proportion (summing to 1.0).
    """
    if not tags:
        return {}

    counts: Dict[str, int] = {}
    total = 0
    for tag in tags:
        family = TERM_TO_FAMILY.get(tag.lower(), "other")
        counts[family] = counts.get(family, 0) + 1
        total += 1

    return {fam: count / total for fam, count in counts.items()}
