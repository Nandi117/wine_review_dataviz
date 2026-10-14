"""
tests/test_schemas_and_distill.py

Automated unit, contract, and resilience tests for Grounded LLM Sensory Distillation.
Validates Feature R1:
1. Pydantic schemas (ExtractedAroma, WineSensoryExtraction) with strict enums.
2. Deterministic Python evidence quote verification (assert quote.lower() in raw_review.lower()).
3. Zero-hallucination guarantee: unverified sommelier attributes are strictly discarded.
4. Local Ollama HTTP client mocking, markdown code block stripping, and error recovery.
5. Checkpointed JSONL distillation cache read, write, resume, and hash determinism.
6. Varietal baseline fallback for aroma-less / non-evaluative reviews (~7.8%).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

from data_pipeline.distill import (
    MASTER_SOMMELIER_SYSTEM_PROMPT,
    DistillationCache,
    extract_sensory_profile_ollama,
    get_varietal_baseline_sensory_string,
    is_non_evaluative_profile,
    verify_extraction,
)
from data_pipeline.schemas import ExtractedAroma, WineSensoryExtraction


# ---------------------------------------------------------------------------
# 1. Pydantic Schemas Tests
# ---------------------------------------------------------------------------

class TestPydanticSensorySchemas:
    """Validates schema structure, default values, and strict literal enums."""

    def test_extracted_aroma_valid(self):
        """Verifies successful instantiation with valid fields."""
        aroma = ExtractedAroma(aroma="blackberry", evidence_quote="ripe blackberry notes")
        assert aroma.aroma == "blackberry"
        assert aroma.evidence_quote == "ripe blackberry notes"

    def test_extracted_aroma_missing_fields(self):
        """Verifies ValidationError when required fields are missing."""
        with pytest.raises(ValidationError):
            ExtractedAroma(aroma="blackberry")  # Missing evidence_quote

        with pytest.raises(ValidationError):
            ExtractedAroma(evidence_quote="some quote")  # Missing aroma

    def test_wine_sensory_extraction_defaults(self):
        """Verifies default values adhere to 'not_mentioned' enums."""
        extraction = WineSensoryExtraction()
        assert extraction.aromas == []
        assert extraction.acidity == "not_mentioned"
        assert extraction.tannins == "not_mentioned"
        assert extraction.body == "not_mentioned"
        assert extraction.oak == "not_mentioned"

    @pytest.mark.parametrize("acidity", ["low", "medium", "high", "not_mentioned"])
    @pytest.mark.parametrize("tannins", ["low", "medium", "high", "not_mentioned"])
    @pytest.mark.parametrize("body", ["light", "medium", "full", "not_mentioned"])
    @pytest.mark.parametrize("oak", ["present", "absent", "not_mentioned"])
    def test_wine_sensory_extraction_valid_enums(self, acidity, tannins, body, oak):
        """Verifies that all allowed literal enum choices are accepted."""
        extraction = WineSensoryExtraction(
            aromas=[ExtractedAroma(aroma="citrus", evidence_quote="fresh citrus")],
            acidity=acidity,
            tannins=tannins,
            body=body,
            oak=oak,
        )
        assert extraction.acidity == acidity
        assert extraction.tannins == tannins
        assert extraction.body == body
        assert extraction.oak == oak

    def test_wine_sensory_extraction_invalid_enums(self):
        """Verifies that unauthorized literal values trigger ValidationError."""
        with pytest.raises(ValidationError):
            WineSensoryExtraction(acidity="extreme_acid")

        with pytest.raises(ValidationError):
            WineSensoryExtraction(body="skinny")

        with pytest.raises(ValidationError):
            WineSensoryExtraction(oak="yes")

    def test_schemas_validation_and_synonyms(self):
        """Verifies pre-validation synonym normalization for common sommelier phrasing."""
        raw_dict = {
            "aromas": [{"aroma": " Plum ", "evidence_quote": " juicy plum "}],
            "acidity": "crisp",
            "tannins": "firm",
            "body": "full-bodied",
            "oak": "vanilla",
        }
        coerced = WineSensoryExtraction.model_validate(raw_dict)
        assert coerced.acidity == "high"
        assert coerced.tannins == "high"
        assert coerced.body == "full"
        assert coerced.oak == "present"
        assert coerced.aromas[0].aroma == "plum"
        assert coerced.aromas[0].evidence_quote == "juicy plum"


# ---------------------------------------------------------------------------
# 2. Deterministic Quote Verification Tests (0% Hallucination)
# ---------------------------------------------------------------------------

class TestDeterministicQuoteVerification:
    """Validates 0% hallucination invariant via exact substring proof matching."""

    def test_verify_extraction_100_percent_match(self):
        """All extracted evidence quotes are present verbatim in review text."""
        review = (
            "A powerful red with intense aromas of ripe blackberry, dark plum, and tobacco leaf. "
            "Firm tannins and high acidity carry the long finish."
        )
        extraction = WineSensoryExtraction(
            aromas=[
                ExtractedAroma(aroma="blackberry", evidence_quote="ripe blackberry"),
                ExtractedAroma(aroma="plum", evidence_quote="dark plum"),
                ExtractedAroma(aroma="tobacco", evidence_quote="tobacco leaf"),
            ],
            acidity="high",
            tannins="high",
            body="full",
            oak="not_mentioned",
        )
        verified = verify_extraction(review, extraction)
        assert verified["aromas"] == ["blackberry", "plum", "tobacco"]
        assert verified["acidity"] == "high"
        assert verified["tannins"] == "high"
        assert verified["body"] == "full"
        assert verified["oak"] == "not_mentioned"

    def test_verify_extraction_filters_hallucinations(self):
        """Any extracted aroma with evidence quote not in the review is discarded."""
        review = "Crisp green apple and Meyer lemon with bright, vibrant acidity."
        extraction = WineSensoryExtraction(
            aromas=[
                ExtractedAroma(aroma="green apple", evidence_quote="green apple"),
                ExtractedAroma(aroma="lemon", evidence_quote="Meyer lemon"),
                # Hallucination 1: quote fabricated
                ExtractedAroma(aroma="vanilla", evidence_quote="toasty vanilla oak"),
                # Hallucination 2: Sommelier misattribution
                ExtractedAroma(aroma="cassis", evidence_quote="black currant"),
            ],
            acidity="high",
            body="light",
        )
        verified = verify_extraction(review, extraction)
        # Only green apple and lemon are kept
        assert verified["aromas"] == ["green apple", "lemon"]
        assert "vanilla" not in verified["aromas"]
        assert "cassis" not in verified["aromas"]

    def test_verify_extraction_case_insensitivity(self):
        """Matching is case-insensitive ('BLACKBERRIES' matches 'blackberries')."""
        review = "Deep notes of BLACKBERRIES and wet crushed gravel."
        extraction = WineSensoryExtraction(
            aromas=[
                ExtractedAroma(aroma="blackberry", evidence_quote="blackberries"),
                ExtractedAroma(aroma="crushed gravel", evidence_quote="CRUSHED GRAVEL"),
            ]
        )
        verified = verify_extraction(review, extraction)
        assert verified["aromas"] == ["blackberry", "crushed gravel"]

    def test_verify_extraction_whitespace_and_empty_quotes(self):
        """Empty or whitespace quotes are rejected and do not cause False matches."""
        review = "Simple and fruit-forward table wine."
        extraction = WineSensoryExtraction(
            aromas=[
                ExtractedAroma(aroma="fruit", evidence_quote=""),
                ExtractedAroma(aroma="table", evidence_quote="   "),
            ]
        )
        verified = verify_extraction(review, extraction)
        assert verified["aromas"] == []

    def test_verify_extraction_deduplication(self):
        """Duplicate canonical aroma tags from multiple quotes are collapsed."""
        review = "Fresh blackberry on the nose, followed by baked blackberry on the palate."
        extraction = WineSensoryExtraction(
            aromas=[
                ExtractedAroma(aroma="blackberry", evidence_quote="Fresh blackberry"),
                ExtractedAroma(aroma="blackberry", evidence_quote="baked blackberry"),
            ]
        )
        verified = verify_extraction(review, extraction)
        assert verified["aromas"] == ["blackberry"]


# ---------------------------------------------------------------------------
# 3. Ollama Client & Error Recovery Tests
# ---------------------------------------------------------------------------

class TestOllamaClientAndExtraction:
    """Validates HTTP API interaction, JSON stripping, and fallback resilience."""

    def test_extract_sensory_profile_ollama_mock_success(self):
        """Verifies clean parsing of Ollama JSON HTTP response."""
        mock_response_json = {
            "response": json.dumps({
                "aromas": [{"aroma": "cassis", "evidence_quote": "pure cassis"}],
                "acidity": "medium",
                "tannins": "high",
                "body": "full",
                "oak": "present",
            })
        }
        with patch("requests.post") as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.json.return_value = mock_response_json

            result = extract_sensory_profile_ollama(
                text="A full-bodied Cabernet with pure cassis and cedar oak.",
                model="llama3:8b",
            )
            assert isinstance(result, WineSensoryExtraction)
            assert len(result.aromas) == 1
            assert result.aromas[0].aroma == "cassis"
            assert result.acidity == "medium"
            assert result.tannins == "high"
            assert result.body == "full"
            assert result.oak == "present"

    def test_extract_sensory_profile_ollama_markdown_code_fences(self):
        """Strips ```json markdown backticks if model wraps the output."""
        raw_llm_output = (
            "```json\n"
            "{\n"
            '  "aromas": [{"aroma": "pear", "evidence_quote": "crisp pear"}],\n'
            '  "acidity": "high",\n'
            '  "tannins": "low",\n'
            '  "body": "light",\n'
            '  "oak": "absent"\n'
            "}\n"
            "```"
        )
        with patch("requests.post") as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.json.return_value = {"response": raw_llm_output}

            result = extract_sensory_profile_ollama("Light white with crisp pear.", model="llama3:8b")
            assert len(result.aromas) == 1
            assert result.aromas[0].aroma == "pear"
            assert result.oak == "absent"

    def test_extract_sensory_profile_ollama_http_failure_fallback(self):
        """Gracefully returns default fallback on network or HTTP error."""
        with patch("requests.post") as mock_post:
            mock_post.side_effect = Exception("Connection refused to 11434")

            result = extract_sensory_profile_ollama("Any review text", model="llama3:8b")
            assert isinstance(result, WineSensoryExtraction)
            assert result.aromas == []
            assert result.body == "not_mentioned"

    def test_system_prompt_critical_rules(self):
        """Verifies system prompt preserves authoritative Master Sommelier rules."""
        prompt = MASTER_SOMMELIER_SYSTEM_PROMPT.lower()
        assert "evidence_quote" in prompt
        assert "not_mentioned" in prompt
        assert "drinking windows" in prompt


# ---------------------------------------------------------------------------
# 4. Checkpointed Distillation Cache Tests
# ---------------------------------------------------------------------------

class TestDistillationCache:
    """Validates JSONL cache persistence, SHA-256 keying, and corruption handling."""

    def test_cache_miss_and_hit(self, tmp_path: Path):
        """Verifies storing and retrieving cached extractions."""
        cache_file = tmp_path / "test_cache.jsonl"
        cache = DistillationCache(cache_file)

        review = "Rich dark cherries and toasted oak."
        assert cache.get(review) is None

        extraction_data = {
            "aromas": [{"aroma": "cherry", "evidence_quote": "dark cherries"}],
            "acidity": "medium",
            "tannins": "medium",
            "body": "medium",
            "oak": "present",
        }
        verified_data = {
            "aromas": ["cherry"],
            "acidity": "medium",
            "tannins": "medium",
            "body": "medium",
            "oak": "present",
        }
        cache.set(review, extraction_data, verified_data)

        hit = cache.get(review)
        assert hit is not None
        assert hit["verified"]["aromas"] == ["cherry"]
        assert hit["verified"]["oak"] == "present"

    def test_cache_persistence_across_instances(self, tmp_path: Path):
        """Verifies that a new cache instance reloads previously persisted records."""
        cache_file = tmp_path / "persistent_cache.jsonl"
        cache1 = DistillationCache(cache_file)
        cache1.set("Review A", {}, {"aromas": ["citrus"]})

        # Create second instance pointing to the same file
        cache2 = DistillationCache(cache_file)
        hit = cache2.get("Review A")
        assert hit is not None
        assert hit["verified"]["aromas"] == ["citrus"]

    def test_cache_hash_determinism(self, tmp_path: Path):
        """Verifies that leading/trailing whitespace variations map to the same SHA-256 hash."""
        cache_file = tmp_path / "hash_cache.jsonl"
        cache = DistillationCache(cache_file)

        raw = "Ripe plum and vanilla.  "
        clean = "Ripe plum and vanilla."
        cache.set(raw, {}, {"aromas": ["plum"]})
        assert cache.get(clean) is not None

    def test_cache_resilience_to_corrupted_lines(self, tmp_path: Path):
        """Corrupted JSON lines in cache file are skipped without terminating execution."""
        cache_file = tmp_path / "corrupt_cache.jsonl"
        valid_row = {
            "hash": hashlib.sha256(b"Valid review").hexdigest(),
            "verified": {"aromas": ["apple"]},
        }
        with open(cache_file, "w", encoding="utf-8") as f:
            f.write(json.dumps(valid_row) + "\n")
            f.write("CORRUPTED NON_JSON LINE {{{{{{{\n")
            f.write(json.dumps({"hash": "second_hash", "verified": {"aromas": ["pear"]}}) + "\n")

        cache = DistillationCache(cache_file)
        assert cache.get("Valid review") is not None
        assert cache.get_by_hash("second_hash") is not None


# ---------------------------------------------------------------------------
# 5. Varietal Baseline Fallback Tests
# ---------------------------------------------------------------------------

class TestVarietalFallback:
    """Validates baseline fallback logic for non-evaluative / aroma-less reviews."""

    def test_varietal_baseline_fallback(self):
        fallback = get_varietal_baseline_sensory_string("Pinot Noir")
        assert fallback == "Wine style: Pinot Noir. Profile: balanced everyday wine with neutral fruit."

    def test_is_non_evaluative_profile(self):
        eval_profile = {"aromas": ["cherry"], "body": "medium"}
        assert not is_non_evaluative_profile(eval_profile)

        non_eval_profile = {"aromas": [], "body": "not_mentioned"}
        assert is_non_evaluative_profile(non_eval_profile)
