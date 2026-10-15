# Sensory Distillation & Zero-Aroma Audit Documentation

## Executive Overview
Following the full dataset distillation across all 129,971 wine reviews using Google Gemini 2.5 Flash Lite via OpenRouter, we conducted a systematic Master Sommelier audit on the zero-aroma subset and an empirical analysis of mineral/terroir descriptor capture across the entire corpus.

---

## 1. Full Dataset Distillation Metrics

- **Total Reviews**: 129,971 (119,953 unique descriptions)
- **Total Verified Aromas**: 536,013 (up from ~270,000 in legacy regex/Qwen)
- **Average Aromas / Wine**: 4.12 aromas/wine with 100.00% exact substring evidence matching
- **Zero-Aroma Reviews**: 1,535 wines (1.28% of corpus), down from 20.2% in legacy runs
- **Macro Clusters ($k=10$)**:
  - Dynamically discovered via Calinski-Harabasz, Davies-Bouldin, and Silhouette composite scoring
  - Completely resolved previous Cluster 4 flavor collapse into rich, distinct clusters
  - Cluster sizes range organically between 7,166 (5.51%) and 20,914 (16.09%)

---

## 2. Zero-Aroma Cohort Audit ($N = 100$)

A random sample of 100 zero-aroma reviews was audited against Master Sommelier tasting standards (UC Davis / CMS):

- **Category A (62.0%) — Truly Zero Aromas**:
  - Food pairings and recipes (*"Merlot and Nero d'Avola... pair with fettuccine and meat sauce or pork roast"*).
  - Viticultural background, château pedigree, and vintage history.
  - Palate structural extraction without named fruit (*"Dry and firm, smothered with hard-edged tannins"*).
  - Rosé color disambiguation (correctly recognized "rose" as wine type, not floral aroma).
- **Category B (15.0%) — Explicitly Muted / Closed**:
  - Review explicitly notes lack of aromatics (*"The nose is muted... palate equally toned down"*, *"bereft of fruit"*, *"flavorless wine with no varietal character"*, *"light and watery"*).
- **Category C (22.0%) — Non-Fruit / Textural Descriptors**:
  - Terroir and minerality notes (*"intensely mineral wine"*, *"granite lagars"*, *"tight stalky character"*).
  - Oak aging texture (*"toastiness does not allow fruit to show through"*, *"creamy new-wood"*).
- **Category D (1.0% - 2.0%) — Extraction Miss**:
  - Exactly 1 clear missed botanical fruit (*ID 1620: "lemon-colored and flavored wine"* where compound syntax led parser to treat lemon as color).
  - 1 borderline umbrella term (*ID 6255: "sweet black fruits"* omitted under strict single-species fruit rule).

**Conclusion**: The 1.28% zero-aroma rate reflects genuine source text absence of aroma descriptors (98%–99% audit accuracy). 91.8% of these wines have valid palate structural features (body, acidity, tannins, oak) and embed accurately by grape variety, region, price, and score.

---

## 3. Minerality & Terroir Capture Analysis

Across the complete 129,971 corpus:
- **12,001 wines** contain explicit, verified mineral descriptors (`mineral`, `stone`, `slate`, `flint`, `chalk`, `saline`).
- **78.2% capture rate** whenever mineral words appear in raw review texts (8,432 / 10,779).
- **Cluster 7 Anchor**: In Cluster 7 (*Citrus, Apple & Grippy Tannins* — 20,914 high-acid white wines), `Mineral` is the **#7 most frequent descriptor** across the entire cluster.
- **Why omitted in 21.8%**: Critics frequently used "minerality" to describe tactile finish/mouthfeel (*"dense mineral texture"*, *"lingering mineral finish"*) or holistic style rather than an olfactory aroma compound.
