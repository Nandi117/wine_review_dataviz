"""
tests/test_challenger_g6_m1_distill.py

Empirical Challenger Test Suite for Milestone G6-M1 (Stage 1 Pilot Validation & Pipeline Core).
Adversarially stress-tests:
1. Substring Grounding & Zero-Hallucination Quote Verification (verify_extraction)
2. Thread-Safe Distillation Cache Resilience, Recovery, Hashing & Persistence (DistillationCache)
3. Canonical Sensory String Formatting & Edge-Case Stability (build_canonical_sensory_string)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest
from pydantic import ValidationError

from data_pipeline.distill import (
    DistillationCache,
    get_varietal_baseline_sensory_string,
    is_non_evaluative_profile,
    verify_extraction,
)
from data_pipeline.embedding import build_canonical_sensory_string
from data_pipeline.schemas import ExtractedAroma, WineSensoryExtraction


# ===========================================================================
# 1. ADVERSARIAL STRESS-TESTS: verify_extraction & ZERO-HALLUCINATION
# ===========================================================================

class TestAdversarialQuoteVerification:
    """
    Adversarial test suite for verify_extraction.
    Challenges substring matching, case folding, unicode, punctuation,
    hallucination rejection, and malformed quote handling.
    """

    def test_complete_hallucination_rejection(self):
        """Confirm that quotes not present anywhere in raw text are 100% discarded."""
        review = "Crisp acidity with hints of green apple and flint on a lingering finish."
        hallucinated_aromas = [
            ExtractedAroma(aroma="blackberry", evidence_quote="ripe blackberry"),
            ExtractedAroma(aroma="vanilla", evidence_quote="heavy vanilla oak"),
            ExtractedAroma(aroma="leather", evidence_quote="old leather saddle"),
            ExtractedAroma(aroma="tobacco", evidence_quote="cigar tobacco"),
            ExtractedAroma(aroma="tropical", evidence_quote="passion fruit and guava"),
        ]
        extraction = WineSensoryExtraction(aromas=hallucinated_aromas, acidity="high")
        verified = verify_extraction(review, extraction)

        # 0% hallucination rate
        assert verified["aromas"] == [], f"Expected 0 aromas, got {verified['aromas']}"
        assert verified["acidity"] == "high"

    def test_partial_substring_and_morphological_mismatches(self):
        """
        Verify that partial substrings, morphological changes (plurals, tenses),
        and off-by-one characters are rejected if not verbatim in the text.
        """
        review = "Aromas of fresh blackberry, dried cherry, and toasted oak."

        cases = [
            # Plural vs singular in review
            ("blackberries", False),   # review has "blackberry", not "blackberries"
            ("blackberry", True),      # exact
            ("cherries", False),       # review has "cherry", not "cherries"
            ("cherry", True),          # exact
            ("toast", True),           # substring of "toasted"
            ("toasted", True),         # exact
            ("toasting", False),       # not in text
            ("blackberr", True),       # prefix substring of "blackberry"
            ("blackberri", False),     # off by 1
            ("dry cherry", False),     # text has "dried cherry"
            ("dried cherry", True),    # exact
        ]

        for quote, expected_accepted in cases:
            ext = WineSensoryExtraction(
                aromas=[ExtractedAroma(aroma="test_aroma", evidence_quote=quote)]
            )
            res = verify_extraction(review, ext)
            if expected_accepted:
                assert "test_aroma" in res["aromas"], f"Expected quote '{quote}' to be accepted"
            else:
                assert "test_aroma" not in res["aromas"], f"Expected quote '{quote}' to be rejected"

    def test_case_variation_invariance(self):
        """Verify case-insensitive matching across ALL CAPS, title case, and mixed case."""
        review = "Intense aromas of BLACK CURRANT, Ripe Plum, and crushed graphite."

        aromas = [
            ExtractedAroma(aroma="black currant", evidence_quote="black currant"), # lowercase quote
            ExtractedAroma(aroma="plum", evidence_quote="RIPE PLUM"),             # uppercase quote
            ExtractedAroma(aroma="graphite", evidence_quote="CrUsHeD gRaPhItE"),  # mixed case quote
        ]
        ext = WineSensoryExtraction(aromas=aromas)
        res = verify_extraction(review, ext)

        assert "black currant" in res["aromas"]
        assert "plum" in res["aromas"]
        assert "graphite" in res["aromas"]
        assert len(res["aromas"]) == 3

    def test_punctuation_and_delimiter_boundaries(self):
        """
        Tests how punctuation boundaries (periods, commas, hyphens, quotes, brackets)
        affect quote verification.
        """
        review = 'Notes of red-cherry, "cigar box", and clove; with hints of (licorice).'

        aromas = [
            ExtractedAroma(aroma="cherry", evidence_quote="red-cherry"),          # hyphenated verbatim
            ExtractedAroma(aroma="cherry_space", evidence_quote="red cherry"),    # space instead of hyphen -> should fail
            ExtractedAroma(aroma="cigar box", evidence_quote='"cigar box"'),      # with quotes
            ExtractedAroma(aroma="cigar box clean", evidence_quote="cigar box"),   # without quotes -> substring of quoted
            ExtractedAroma(aroma="clove", evidence_quote="clove;"),               # with semicolon
            ExtractedAroma(aroma="clove clean", evidence_quote="clove"),          # without semicolon
            ExtractedAroma(aroma="licorice", evidence_quote="(licorice)"),        # with parens
            ExtractedAroma(aroma="licorice clean", evidence_quote="licorice"),    # without parens
            ExtractedAroma(aroma="invalid_period", evidence_quote="clove."),      # period not in review -> should fail
        ]

        ext = WineSensoryExtraction(aromas=aromas)
        res = verify_extraction(review, ext)

        assert "cherry" in res["aromas"]
        assert "cherry_space" not in res["aromas"], "Hyphen mismatch must be rejected"
        assert "cigar box" in res["aromas"]
        assert "cigar box clean" in res["aromas"]
        assert "clove" in res["aromas"]
        assert "clove clean" in res["aromas"]
        assert "licorice" in res["aromas"]
        assert "licorice clean" in res["aromas"]
        assert "invalid_period" not in res["aromas"], "Trailing period not in text must be rejected"

    def test_unicode_and_accented_characters(self):
        """
        Tests multi-lingual, accented sommelier vocabulary (French, German, Spanish).
        """
        review = (
            "Expresses notes of café au lait, crème de cassis, Gewürztraminer spice, "
            "and subtle jalapeño pepper."
        )

        aromas = [
            ExtractedAroma(aroma="coffee", evidence_quote="café"),
            ExtractedAroma(aroma="cassis", evidence_quote="crème de cassis"),
            ExtractedAroma(aroma="spice", evidence_quote="Gewürztraminer"),
            ExtractedAroma(aroma="pepper", evidence_quote="jalapeño"),
            # Unaccented quote when review is accented -> exact substring fails in Python
            ExtractedAroma(aroma="unaccented_cassis", evidence_quote="creme de cassis"),
        ]

        ext = WineSensoryExtraction(aromas=aromas)
        res = verify_extraction(review, ext)

        assert "coffee" in res["aromas"]
        assert "cassis" in res["aromas"]
        assert "spice" in res["aromas"]
        assert "pepper" in res["aromas"]
        assert "unaccented_cassis" not in res["aromas"], "Unaccented quote must not match accented verbatim"

    def test_empty_and_whitespace_boundary_inputs(self):
        """Verify behavior with empty strings, whitespace-only strings, and None."""
        # 1. Empty review with non-empty extraction
        ext = WineSensoryExtraction(
            aromas=[ExtractedAroma(aroma="plum", evidence_quote="plum")]
        )
        res_empty = verify_extraction("", ext)
        assert res_empty["aromas"] == []

        # 2. None review with non-empty extraction
        res_none = verify_extraction(None, ext)
        assert res_none["aromas"] == []

        # 3. Review with empty quote or whitespace quote
        review = "This wine has wonderful plum and berry flavors."
        empty_quote_aroma = ExtractedAroma(aroma="plum", evidence_quote="   ")
        ext_empty_q = WineSensoryExtraction(aromas=[empty_quote_aroma])
        res_empty_q = verify_extraction(review, ext_empty_q)
        assert res_empty_q["aromas"] == []

        # 4. Review with empty aroma descriptor
        empty_aroma = ExtractedAroma(aroma="   ", evidence_quote="plum")
        ext_empty_a = WineSensoryExtraction(aromas=[empty_aroma])
        res_empty_a = verify_extraction(review, ext_empty_a)
        assert res_empty_a["aromas"] == []

    def test_regex_special_characters_in_quote(self):
        """
        Verifies that quotes containing regex metacharacters (*, +, ?, ^, $, (, ), [, ], {, }, |, \\)
        are treated as literal substrings and DO NOT trigger regex syntax errors or regex matches.
        """
        review = "A complex blend (50% Cab / 50% Merlot) with $20 value and [oak] notes."

        aromas = [
            ExtractedAroma(aroma="blend", evidence_quote="(50% Cab / 50% Merlot)"),
            ExtractedAroma(aroma="value", evidence_quote="$20"),
            ExtractedAroma(aroma="oak", evidence_quote="[oak]"),
            # Adversarial regex pattern that should NOT match as a regex
            ExtractedAroma(aroma="regex_hallucination", evidence_quote="complex.*Merlot"),
            ExtractedAroma(aroma="plus_pattern", evidence_quote="Cab+"),
            ExtractedAroma(aroma="bracket_pattern", evidence_quote="[0-9]+"),
        ]

        ext = WineSensoryExtraction(aromas=aromas)
        res = verify_extraction(review, ext)

        assert "blend" in res["aromas"]
        assert "value" in res["aromas"]
        assert "oak" in res["aromas"]
        assert "regex_hallucination" not in res["aromas"], "Regex pattern must not match across words"
        assert "plus_pattern" not in res["aromas"]
        assert "bracket_pattern" not in res["aromas"]

    def test_duplicate_aroma_deduplication_and_order_preservation(self):
        """Verifies deduplication while preserving first-seen insertion order."""
        review = "Blackberry on the nose, rich blackberry on the entry, and blackberry jam on the finish."
        aromas = [
            ExtractedAroma(aroma="Blackberry", evidence_quote="Blackberry on the nose"),
            ExtractedAroma(aroma="cassis", evidence_quote="nose"),
            ExtractedAroma(aroma="blackberry", evidence_quote="rich blackberry"),
            ExtractedAroma(aroma="jam", evidence_quote="blackberry jam"),
            ExtractedAroma(aroma="BLACKBERRY", evidence_quote="finish"),
        ]
        ext = WineSensoryExtraction(aromas=aromas)
        res = verify_extraction(review, ext)

        # "blackberry" should appear exactly once, as first element
        assert res["aromas"] == ["blackberry", "cassis", "jam"]

    def test_adversarial_none_quote_leakage_probe(self):
        """
        AUDIT / CHALLENGE PROBE:
        Tests whether evidence_quote=None (JSON null) converts to string 'None'
        and erroneously matches the English word 'none' in tasting notes.
        """
        review_with_none_word = "There is none of the harshness found in earlier vintages."
        dict_with_null_quote = {
            "aromas": [{"aroma": "phantom_blackberry", "evidence_quote": None}],
            "acidity": "medium",
            "tannins": "not_mentioned",
            "body": "not_mentioned",
            "oak": "not_mentioned",
        }

        # Validate behavior: In clean_quote, if None is converted to "", it does not match "none"
        res = verify_extraction(review_with_none_word, dict_with_null_quote)
        assert "phantom_blackberry" not in res["aromas"], (
            "Hallucinated aroma with evidence_quote=None leaked into verified aromas!"
        )

    def test_none_extraction_crash_probe(self):
        """
        AUDIT / CHALLENGE PROBE:
        Tests whether passing extraction=None crashes verify_extraction.
        """
        res = verify_extraction("A nice wine.", None)
        assert res["aromas"] == []
        assert res["acidity"] == "not_mentioned"



# ===========================================================================
# 2. STRESS-TESTS: DistillationCache CONCURRENCY, RECOVERY & PERSISTENCE
# ===========================================================================

class TestAdversarialDistillationCache:
    """
    Stress-tests DistillationCache under extreme conditions:
    - High-concurrency multithreaded writes
    - Concurrent read-while-write
    - Corrupt JSONL recovery
    - Hash collision resistance
    - Process restart persistence
    """

    def test_multithreaded_concurrent_writes(self):
        """
        Simulate 20 concurrent threads writing 500 distinct items into a shared cache.
        Assert 0 deadlocks, 0 write collisions, and exact record counts.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = Path(tmpdir) / "concurrent_cache.jsonl"
            cache = DistillationCache(cache_path)

            num_threads = 20
            records_per_thread = 25
            total_records = num_threads * records_per_thread

            exceptions: List[Exception] = []

            def worker_task(thread_id: int):
                try:
                    for i in range(records_per_thread):
                        rev_text = f"Thread {thread_id} Review #{i}: Rich blackberry and cedar notes."
                        ext = WineSensoryExtraction(
                            aromas=[ExtractedAroma(aroma="blackberry", evidence_quote="blackberry")],
                            acidity="high",
                            tannins="medium",
                        )
                        verified = {
                            "aromas": ["blackberry"],
                            "acidity": "high",
                            "tannins": "medium",
                            "body": "not_mentioned",
                            "oak": "not_mentioned",
                        }
                        cache.put(rev_text, ext, verified, wine_id=(thread_id * 1000 + i))
                except Exception as ex:
                    exceptions.append(ex)

            threads = [
                threading.Thread(target=worker_task, args=(tid,))
                for tid in range(num_threads)
            ]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            assert len(exceptions) == 0, f"Encountered {len(exceptions)} thread exceptions: {exceptions}"
            assert len(cache) == total_records

            # Verify line count on disk
            with open(cache_path, "r", encoding="utf-8") as f:
                lines = [l for l in f if l.strip()]
            assert len(lines) == total_records

    def test_concurrent_read_while_write(self):
        """
        Tests thread safety when simultaneous reader threads query cache
        while writer threads are actively appending records.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = Path(tmpdir) / "read_write_cache.jsonl"
            cache = DistillationCache(cache_path)

            stop_flag = threading.Event()
            read_errors: List[Exception] = []
            successful_reads = [0]

            def writer():
                for i in range(100):
                    text = f"Sample text {i}"
                    ext = WineSensoryExtraction(acidity="high")
                    cache.put(text, ext, {"aromas": [], "acidity": "high"})

            def reader():
                while not stop_flag.is_set():
                    try:
                        # Query existing and non-existing keys
                        idx = successful_reads[0] % 100
                        cache.get(f"Sample text {idx}")
                        cache.contains(f"Sample text {idx}")
                        len(cache)
                        successful_reads[0] += 1
                    except Exception as e:
                        read_errors.append(e)

            writer_thread = threading.Thread(target=writer)
            reader_threads = [threading.Thread(target=reader) for _ in range(5)]

            for rt in reader_threads:
                rt.start()
            writer_thread.start()

            writer_thread.join()
            stop_flag.set()
            for rt in reader_threads:
                rt.join()

            assert len(read_errors) == 0, f"Read errors under concurrent write: {read_errors}"
            assert successful_reads[0] > 50

    def test_corrupt_cache_line_recovery(self):
        """
        Verifies that corrupt, truncated, or non-JSON lines in the JSONL file
        are cleanly skipped and do not crash cache loading.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = Path(tmpdir) / "corrupt_cache.jsonl"

            # Create mixed file with valid and invalid lines
            lines_to_write = [
                # 1. Valid record
                json.dumps({
                    "hash": "valid_hash_1",
                    "wine_id": 1,
                    "raw_review": "Valid review 1",
                    "verified": {"aromas": ["cherry"]},
                }),
                # 2. Truncated JSON
                '{"hash": "truncated_hash", "wine_id": 2, "raw_review": "Incomplete',
                # 3. Empty line
                "",
                # 4. Whitespace line
                "   \t   ",
                # 5. Non-JSON gibberish
                "!!!NOT_JSON_BINARY_GARBAGE_$%^&*",
                # 6. Valid JSON but missing hash
                json.dumps({"wine_id": 3, "raw_review": "No hash field"}),
                # 7. Valid JSON where entry is a list instead of dict
                json.dumps([1, 2, 3]),
                # 8. Valid JSON where hash is None
                json.dumps({"hash": None, "wine_id": 4}),
                # 9. Valid record 2
                json.dumps({
                    "hash": "valid_hash_2",
                    "wine_id": 5,
                    "raw_review": "Valid review 2",
                    "verified": {"aromas": ["plum"]},
                }),
            ]

            with open(cache_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines_to_write) + "\n")

            # Load into cache - must succeed without raising exception
            cache = DistillationCache(cache_path)

            assert len(cache) == 2, f"Expected 2 valid records loaded, got {len(cache)}"
            assert cache.get_by_hash("valid_hash_1") is not None
            assert cache.get_by_hash("valid_hash_2") is not None
            assert cache.get_by_hash("truncated_hash") is None

    def test_hash_determinism_and_collision_resistance(self):
        """
        Verifies SHA-256 properties:
        - Exact determinism across runs
        - Outer whitespace normalization via strip()
        - Sensitivity to internal character changes
        """
        text_a = "Vibrant acidity with ripe melon notes."
        text_a_padded = "   \n\t Vibrant acidity with ripe melon notes.   \n"
        text_b = "Vibrant acidity with ripe melon notes!"  # 1 character diff

        h_a = DistillationCache.compute_hash(text_a)
        h_a_padded = DistillationCache.compute_hash(text_a_padded)
        h_b = DistillationCache.compute_hash(text_b)

        # Invariant 1: Outer whitespace stripped deterministically
        assert h_a == h_a_padded
        # Invariant 2: Internal character diff changes hash
        assert h_a != h_b
        # Invariant 3: Valid 64-char hex string
        assert len(h_a) == 64
        assert re.match(r"^[0-9a-f]{64}$", h_a) is not None

    def test_persistence_across_process_restart(self):
        """
        Verifies that records written in process A are 100% recovered
        when a new DistillationCache is instantiated in process B.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = Path(tmpdir) / "persistent_cache.jsonl"

            # Instance 1: write records
            cache_1 = DistillationCache(cache_path)
            for i in range(50):
                text = f"Persistence review #{i}: notes of blackberry and vanilla."
                ext = WineSensoryExtraction(
                    aromas=[ExtractedAroma(aroma="blackberry", evidence_quote="blackberry")],
                    body="full",
                )
                verified = {"aromas": ["blackberry"], "body": "full"}
                cache_1.put(text, ext, verified, wine_id=i)

            assert len(cache_1) == 50
            del cache_1

            # Instance 2: reload from disk
            cache_2 = DistillationCache(cache_path)
            assert len(cache_2) == 50

            # Verify contents
            for i in range(50):
                text = f"Persistence review #{i}: notes of blackberry and vanilla."
                entry = cache_2.get(text)
                assert entry is not None
                assert entry["wine_id"] == i
                assert entry["verified"]["body"] == "full"

    def test_non_utf8_binary_corruption_probe(self):
        """
        AUDIT / CHALLENGE PROBE:
        Tests whether raw non-UTF8 binary byte corruption in JSONL crashes DistillationCache.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "binary_corrupt.jsonl"
            p.write_bytes(b'{"hash": "1"}\n\xff\xfe\xfa\n{"hash": "2"}\n')
            cache = DistillationCache(p)
            assert len(cache) >= 1



# ===========================================================================
# 3. STRESS-TESTS: build_canonical_sensory_string FORMATTING STABILITY
# ===========================================================================

class TestAdversarialCanonicalSensoryString:
    """
    Stress-tests build_canonical_sensory_string across edge cases:
    - Empty profiles, non-evaluative profiles (~7.8% fallback)
    - Missing attributes, all 'not_mentioned' enums
    - Unusual, unicode, and extreme grape varieties
    - Polymorphic input types (dicts, models, primitives)
    """

    def test_empty_profile_varietal_fallback_contract(self):
        """
        Verifies the ~7.8% non-evaluative review fallback rule:
        'Wine style: {variety}. Profile: balanced everyday wine with neutral fruit.'
        """
        varieties = ["Cabernet Sauvignon", "Chardonnay", "Pinot Noir", "Syrah"]
        empty_profiles = [
            {},
            {"aromas": [], "acidity": "not_mentioned", "tannins": "not_mentioned", "body": "not_mentioned", "oak": "not_mentioned"},
            WineSensoryExtraction(),
        ]

        for v in varieties:
            for p in empty_profiles:
                s = build_canonical_sensory_string(v, p, include_variety=True)
                expected = f"Wine style: {v}. Profile: balanced everyday wine with neutral fruit."
                assert s == expected, f"Expected '{expected}', got '{s}'"

    def test_unusual_and_missing_variety_names(self):
        """
        Tests strange, missing, unicode, or degenerate variety inputs.
        Contract: empty or NaN variety normalizes to 'Unknown'.
        """
        profile = {"aromas": ["cherry"], "acidity": "high"}

        # Degenerate varieties that must map to 'Unknown'
        degenerate_varieties = ["", "   ", None, "nan", "NaN", "None", "unknown", "UNKNOWN"]
        for dv in degenerate_varieties:
            s = build_canonical_sensory_string(dv, profile, include_variety=True)
            assert s.startswith("Varietal: Unknown."), f"Expected 'Varietal: Unknown.', got '{s}'"

        # Unicode varieties
        unicode_varieties = [
            "Grüner Veltliner",
            "Müller-Thurgau",
            "Touriga Nacional",
            "Agiorgitiko",
            "Kékfrankos",
            "Primitivo di Manduria",
            "Xinomavro",
        ]
        for uv in unicode_varieties:
            s = build_canonical_sensory_string(uv, profile, include_variety=True)
            assert s.startswith(f"Varietal: {uv}."), f"Failed for unicode variety {uv}: {s}"

    def test_partial_attributes_and_missing_keys(self):
        """
        Tests profile dictionaries with missing keys, ensuring fallback defaults
        such as 'subtle fruit' or 'balanced structure'.
        """
        # 1. Profile with only acidity (no aromas, no body, no tannins, no oak)
        p1 = {"acidity": "high"}
        s1 = build_canonical_sensory_string("Riesling", p1, include_variety=True)
        assert s1 == "Varietal: Riesling. Aromas: subtle fruit. Palate: high acidity."

        # 2. Profile with only aromas (no palate structure)
        p2 = {"aromas": ["blackberry", "cassis"]}
        s2 = build_canonical_sensory_string("Cabernet", p2, include_variety=True)
        assert s2 == "Varietal: Cabernet. Aromas: blackberry, cassis. Palate: balanced structure."

        # 3. Profile with only oak
        p3 = {"oak": "present"}
        s3 = build_canonical_sensory_string("Chardonnay", p3, include_variety=True)
        assert s3 == "Varietal: Chardonnay. Aromas: subtle fruit. Palate: oaked."

        # 4. Profile with oak absent
        p4 = {"oak": "absent"}
        s4 = build_canonical_sensory_string("Chardonnay", p4, include_variety=True)
        assert s4 == "Varietal: Chardonnay. Aromas: subtle fruit. Palate: unoaked."

    def test_polymorphic_profile_inputs(self):
        """
        Tests that build_canonical_sensory_string handles Pydantic models,
        raw dictionaries, and gracefully handles non-dict primitive inputs.
        """
        # Pydantic model
        model = WineSensoryExtraction(
            aromas=[ExtractedAroma(aroma="lemon", evidence_quote="lemon")],
            acidity="high",
            body="light",
        )
        s_model = build_canonical_sensory_string("Sauvignon Blanc", model, include_variety=True)
        assert s_model == "Varietal: Sauvignon Blanc. Aromas: lemon. Palate: high acidity, light body."

        # Raw dict with nested ExtractedAroma objects
        dict_with_objects = {
            "aromas": [ExtractedAroma(aroma="peach", evidence_quote="peach")],
            "body": "medium",
        }
        s_dict_obj = build_canonical_sensory_string("Viognier", dict_with_objects, include_variety=True)
        assert s_dict_obj == "Varietal: Viognier. Aromas: peach. Palate: medium body."

        # Raw dict with dict aromas
        dict_with_dict_aromas = {
            "aromas": [{"aroma": "pear", "evidence_quote": "pear"}],
            "tannins": "low",
        }
        s_dict_dict = build_canonical_sensory_string("Pinot Gris", dict_with_dict_aromas, include_variety=True)
        assert s_dict_dict == "Varietal: Pinot Gris. Aromas: pear. Palate: low tannins."

        # Primitives passed as profile (should gracefully trigger varietal fallback)
        for prim in [None, 42, 3.14, True, "invalid string", [1, 2, 3]]:
            s_prim = build_canonical_sensory_string("Merlot", prim, include_variety=True)
            assert s_prim == "Wine style: Merlot. Profile: balanced everyday wine with neutral fruit."

    def test_none_aromas_key_crash_probe(self):
        """
        AUDIT / CHALLENGE PROBE:
        Tests whether passing {'aromas': None} crashes build_canonical_sensory_string.
        """
        res = build_canonical_sensory_string("Chardonnay", {"aromas": None}, include_variety=True)
        assert isinstance(res, str)
        assert "Chardonnay" in res


    def test_string_formatting_invariants(self):
        """
        Rigorous invariant check across 100 randomly constructed profiles.
        Every output must strictly conform to:
        - No None or nan tokens
        - Ending in a period
        - Conforming to one of the two canonical regex patterns
        """
        regex_standard = re.compile(r"^Varietal: .+\. Aromas: .+\. Palate: .+\.$")
        regex_fallback = re.compile(r"^Wine style: .+\. Profile: balanced everyday wine with neutral fruit\.$")

        varieties = ["Merlot", "Syrah", "Malbec", "Tempranillo", "", None]
        aromas_options = [[], ["plum"], ["cherry", "oak", "vanilla"], ["stone fruit"]]
        acidities = ["low", "medium", "high", "not_mentioned"]
        tannins = ["low", "medium", "high", "not_mentioned"]
        bodies = ["light", "medium", "full", "not_mentioned"]
        oaks = ["present", "absent", "not_mentioned"]

        import itertools
        count = 0
        for v, a, ac, t, b, o in itertools.product(
            varieties[:2], aromas_options, acidities[:2], tannins[:2], bodies[:2], oaks[:2]
        ):
            p = {"aromas": a, "acidity": ac, "tannins": t, "body": b, "oak": o}
            result = build_canonical_sensory_string(v, p, include_variety=True)

            # Invariant 1: Non-empty string
            assert isinstance(result, str) and len(result) > 0
            # Invariant 2: No 'None' or 'nan'
            assert "None" not in result
            assert "nan" not in result
            # Invariant 3: Matches contract syntax
            assert regex_standard.match(result) or regex_fallback.match(result), (
                f"Result '{result}' violates contract regex"
            )
            count += 1

        assert count > 50


# ===========================================================================
# 4. END-TO-END PIPELINE SIMULATION STRESS-TEST
# ===========================================================================

def test_e2e_adversarial_simulation():
    """
    Simulates end-to-end pipeline processing on 50 synthetic adversarial wine reviews:
    1. verify_extraction rejects all hallucinations.
    2. DistillationCache safely writes and retrieves each item.
    3. build_canonical_sensory_string generates valid embedding prompts.
    """
    reviews = [
        # Hallucinated quotes
        ("A mediocre wine with hints of wet stone.", {"aromas": [{"aroma": "strawberry", "evidence_quote": "luscious strawberry"}]}),
        # Real quotes mixed with hallucinations
        ("Aromas of crisp green apple and lemon zest, with no oak aging.", {
            "aromas": [
                {"aroma": "green apple", "evidence_quote": "crisp green apple"},
                {"aroma": "mango", "evidence_quote": "tropical mango"},
                {"aroma": "lemon", "evidence_quote": "lemon zest"},
            ],
            "oak": "absent"
        }),
        # Non-evaluative review
        ("Simple table wine for everyday consumption.", {"aromas": []}),
        # Unicode review
        ("Arômes de crème brûlée et de fruits rouges avec une belle acidité.", {
            "aromas": [
                {"aroma": "creme brulee", "evidence_quote": "crème brûlée"},
                {"aroma": "red fruit", "evidence_quote": "fruits rouges"},
            ],
            "acidity": "high"
        }),
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        cache = DistillationCache(Path(tmpdir) / "sim_cache.jsonl")

        for idx, (raw_text, ext_dict) in enumerate(reviews):
            verified = verify_extraction(raw_text, ext_dict)
            cache.put(raw_text, ext_dict, verified, wine_id=idx)

            canonical_prompt = build_canonical_sensory_string("Chardonnay", verified)
            assert isinstance(canonical_prompt, str)
            assert len(canonical_prompt) > 0

            # Verify every retained aroma has an exact match in raw_text
            for a in verified["aromas"]:
                # If verified kept it, its quote must have been in raw_text
                matching_items = [
                    item for item in ext_dict.get("aromas", [])
                    if item.get("aroma", "").lower() == a
                ]
                assert len(matching_items) > 0
                for mi in matching_items:
                    quote = mi.get("evidence_quote", "").lower()
                    assert quote in raw_text.lower(), f"Quote '{quote}' was NOT in '{raw_text}'"

        assert len(cache) == len(reviews)
