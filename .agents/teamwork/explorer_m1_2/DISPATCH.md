# Dispatch — Explorer M1-2 (Sommelier Aroma Lexicon & NLP Bi-grams)

**Identity**: Explorer M1-2 (`teamwork_preview_explorer`)
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\explorer_m1_2`
**Parent**: Project Orchestrator (`c9c79f42-c6c6-4389-8dbd-4889342e1823`)

## Objective
Read `c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md` and `c:\wine_review_dataviz\.agents\teamwork\PROJECT.md`.
Focus on Milestone 1 — Feature 2: UC Davis Aroma Wheel Lexicon & Bi-gram Matching (`data_pipeline/lexicon.py`):
1. Design the hardcoded industry-standard wine aroma lexicon dictionary:
   - Primary aroma families (Fruity: citrus, berry, tree, tropical, dried; Floral; Spicy; Vegetal/Herbal; Earthy; Oak/Aging: vanilla, cedar, toast, tobacco, cigar box; Chemical/Mineral: flint, wet stone, petroleum).
   - Sommelier bi-grams (e.g., "black cherry", "dark plum", "green apple", "meyer lemon", "french oak", "white pepper", "crushed gravel", "baking spice", "orange blossom", "cigar box", "dried herb", "vanilla bean").
2. Design high-performance token extraction / matching across 130,000 wine review descriptions:
   - Regex / token windowing vs Aho-Corasick / Flashtext vs CountVectorizer vocabulary.
   - Producing extracted aroma tag lists and filtered bi-gram feature matrices for downstream clustering.
Communicate completion back to orchestrator via `send_message`.

## 2026-10-06T15:08:24Z
You are Explorer M1-2 for the wine review 3D WebGL data visualization dashboard project.
Your working directory is c:\wine_review_dataviz\.agents\teamwork\explorer_m1_2
Read ORIGINAL_REQUEST.md at c:\wine_review_dataviz\.agents\teamwork\ORIGINAL_REQUEST.md, PROJECT.md at c:\wine_review_dataviz\.agents\teamwork\PROJECT.md, and your dispatch brief at c:\wine_review_dataviz\.agents\teamwork\explorer_m1_2\DISPATCH.md.
Investigate and design Milestone 1 Feature 2: UC Davis Aroma Wheel Lexicon & NLP Bi-grams (data_pipeline/lexicon.py).
- Build the comprehensive sommelier aroma lexicon hierarchy and high-speed bi-gram extraction strategy across 130k reviews.
- Deliver your report in exploration_report.md and handoff.md.
Send a completion message to parent orchestrator (c9c79f42-c6c6-4389-8dbd-4889342e1823) via send_message when complete.

