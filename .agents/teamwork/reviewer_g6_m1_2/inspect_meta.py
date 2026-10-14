import json
from pathlib import Path

meta_file = Path("tests/data/pilot_500_meta.json")
with open(meta_file, "r", encoding="utf-8") as f:
    meta = json.load(f)

print("Root keys:", list(meta.keys()))
print(f"record_count: {meta.get('record_count')}")
print(f"cluster_count: {meta.get('cluster_count')}")
print(f"number of clusters: {len(meta.get('clusters', []))}")
print(f"number of wines: {len(meta.get('wines', []))}")
print(f"number of regions: {len(meta.get('regions', []))}")

# Check clusters
clusters = meta.get("clusters", [])
assert len(clusters) == meta.get("cluster_count"), "Cluster count mismatch"
for c in clusters:
    cid = c.get("id")
    title = c.get("title")
    count = c.get("count")
    pct = c.get("percentage")
    top_aromas = c.get("top_aromas", [])
    varieties = c.get("top_varieties", [])
    struct = c.get("structure_profile", {})
    print(f"Cluster {cid}: \"{title}\" (count={count}, {pct:.1f}%), top aromas={top_aromas[:3]}, struct={struct}")

# Check wines
wines = meta.get("wines", [])
assert len(wines) == 500, f"Expected 500 wines, got {len(wines)}"
missing_aromas = 0
missing_structure = 0
structure_values = {"acidity": set(), "tannins": set(), "body": set(), "oak": set()}
total_aroma_tags = 0

for w in wines:
    if "aroma_tags" not in w or not isinstance(w["aroma_tags"], list):
        missing_aromas += 1
    else:
        total_aroma_tags += len(w["aroma_tags"])
        
    if "structure" not in w or not isinstance(w["structure"], dict):
        missing_structure += 1
    else:
        s = w["structure"]
        for k in ["acidity", "tannins", "body", "oak"]:
            if k in s:
                structure_values[k].add(s[k])
            else:
                missing_structure += 1

print(f"Wines with missing aroma_tags: {missing_aromas}")
print(f"Wines with missing structure: {missing_structure}")
print(f"Total aroma tags across 500 wines: {total_aroma_tags} (avg {total_aroma_tags / len(wines):.2f}/wine)")
print(f"Structure enum values observed:")
for k, vals in structure_values.items():
    print(f"  {k}: {sorted(list(vals))}")

print("\nSample wine 0:")
print(json.dumps(wines[0], indent=2))
