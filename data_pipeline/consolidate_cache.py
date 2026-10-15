"""
data_pipeline/consolidate_cache.py

Consolidates the 10 Gemini 2.5 Flash Lite shards into the canonical distill_cache.jsonl.
Preserves backwards compatibility with DistillationCache and WineSensoryExtraction.
"""

import os
import sys
import json
import hashlib
import shutil
from pathlib import Path
from datetime import datetime, timezone

PROJECT_ROOT = Path("c:/wine_review_dataviz")
CACHE_DIR = PROJECT_ROOT / "data_pipeline" / "cache"
SHARDS_DIR = CACHE_DIR / "gemini_shards"
OLD_CACHE = CACHE_DIR / "distill_cache.jsonl"
BACKUP_CACHE = CACHE_DIR / "distill_cache_qwen_legacy.jsonl"
NEW_CACHE = CACHE_DIR / "distill_cache.jsonl"

def compute_hash(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()

def main():
    print("=" * 70)
    print("CONSOLIDATING GEMINI SHARDS INTO CANONICAL DISTILLATION CACHE")
    print("=" * 70)

    # 1. Backup old cache if not already backed up
    if OLD_CACHE.exists() and not BACKUP_CACHE.exists():
        print(f"Backing up existing cache to {BACKUP_CACHE}...")
        shutil.move(OLD_CACHE, BACKUP_CACHE)
    elif OLD_CACHE.exists() and BACKUP_CACHE.exists():
        print("Legacy backup already exists. Overwriting active cache.")

    # 2. Gather all shards
    shards = sorted(list(SHARDS_DIR.glob("shard_*.jsonl")))
    print(f"Found {len(shards)} shard files to merge.")

    total_records = 0
    now_iso = datetime.now(timezone.utc).isoformat()
    seen_hashes = set()

    temp_cache = CACHE_DIR / "distill_cache_temp.jsonl"
    with open(temp_cache, "w", encoding="utf-8") as out_f:
        for shard in shards:
            print(f"Reading {shard.name}...")
            with open(shard, "r", encoding="utf-8") as in_f:
                for line in in_f:
                    line = line.strip()
                    if not line:
                        continue
                    rec = json.loads(line)
                    raw_review = rec.get("raw_review", "")
                    h = compute_hash(raw_review)
                    if h in seen_hashes:
                        continue
                    seen_hashes.add(h)

                    w_id = rec.get("wine_id")
                    aromas_list = rec.get("aromas", [])
                    struct = rec.get("structure", {})

                    # Format for WineSensoryExtraction model
                    extraction_aromas = [
                        {"aroma": a.get("name", ""), "evidence_quote": a.get("quote", "")}
                        for a in aromas_list
                    ]
                    verified_aroma_names = [a.get("name", "") for a in aromas_list if a.get("name")]
                    # Deduplicate while preserving order
                    deduped_names = list(dict.fromkeys(verified_aroma_names))

                    def clean_struct_val(val):
                        if isinstance(val, dict):
                            val = val.get("value", val.get("level", val.get("rating", "not_mentioned")))
                        if val is None or not isinstance(val, (str, int, float)):
                            return "not_mentioned"
                        v = str(val).lower().strip()
                        return v if v else "not_mentioned"

                    clean_acid = clean_struct_val(struct.get("acid"))
                    clean_tannin = clean_struct_val(struct.get("tannin"))
                    clean_body = clean_struct_val(struct.get("body"))
                    clean_oak = clean_struct_val(struct.get("oak"))

                    canonical_entry = {
                        "hash": h,
                        "wine_id": w_id,
                        "raw_review": raw_review,
                        "extraction": {
                            "aromas": extraction_aromas,
                            "acidity": clean_acid,
                            "tannins": clean_tannin,
                            "body": clean_body,
                            "oak": clean_oak
                        },
                        "verified": {
                            "aromas": deduped_names,
                            "acidity": clean_acid,
                            "tannins": clean_tannin,
                            "body": clean_body,
                            "oak": clean_oak
                        },
                        "timestamp": now_iso
                    }
                    out_f.write(json.dumps(canonical_entry, ensure_ascii=False) + "\n")
                    total_records += 1

    # Atomic replace
    if NEW_CACHE.exists():
        NEW_CACHE.unlink()
    temp_cache.rename(NEW_CACHE)

    print("=" * 70)
    print(f"SUCCESS: Consolidated {total_records:,} records into {NEW_CACHE}")
    print(f"File size: {NEW_CACHE.stat().st_size / 1e6:.2f} MB")
    print("=" * 70)

if __name__ == "__main__":
    main()
