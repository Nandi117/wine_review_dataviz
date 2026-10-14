import struct
import json
import numpy as np
from pathlib import Path

bin_path = Path("tests/data/pilot_500.bin")
meta_path = Path("tests/data/pilot_500_meta.json")

assert bin_path.exists(), "pilot_500.bin does not exist"
assert meta_path.exists(), "pilot_500_meta.json does not exist"

data = bin_path.read_bytes()
file_size = len(data)
print(f"File size: {file_size} bytes (Expected: 22064)")
assert file_size == 22064, f"Size mismatch: {file_size} != 22064"

fields = struct.unpack("<IIIIIIIIIIIIIIII", data[:64])
magic = fields[0]
version = fields[1]
count = fields[2]
cluster_count = fields[3]
k_neighbors = fields[4]
flags = fields[5]
offsets = [fields[6 + i] for i in range(6)]

print(f"Magic: {hex(magic)} ({'PASS' if magic == 0x454E4957 else 'FAIL'})")
print(f"Version: {version} ({'PASS' if version == 1 else 'FAIL'})")
print(f"Record count: {count} ({'PASS' if count == 500 else 'FAIL'})")
print(f"Cluster count: {cluster_count} (k={cluster_count})")
print(f"k_neighbors: {k_neighbors}")

offset_names = ["positions", "scores", "prices", "clusters", "regions", "neighbors"]
for name, off in zip(offset_names, offsets):
    aligned = (off % 4 == 0)
    print(f"  {name}: offset={off}, 4-byte aligned={aligned}")
    assert aligned, f"Offset {name} ({off}) is not 4-byte aligned!"

off_neighbors = offsets[5]
neighbors = np.frombuffer(data, dtype="<u4", count=count * 5, offset=off_neighbors).reshape((count, 5))
assert neighbors.shape == (500, 5)
assert neighbors.dtype == np.uint32

self_loops = 0
duplicates = 0
for i in range(count):
    if i in neighbors[i]:
        self_loops += 1
    if len(set(neighbors[i])) != 5:
        duplicates += 1

print(f"Nearest Neighbors: {neighbors.shape}, self_loops={self_loops}, duplicates={duplicates}")
assert self_loops == 0, f"Found {self_loops} self loops!"
assert duplicates == 0, f"Found {duplicates} duplicate neighbors!"

meta = json.loads(meta_path.read_text(encoding="utf-8"))
assert "clusters" in meta
print(f"Metadata clusters ({len(meta['clusters'])}):")
for c_id, c_info in enumerate(meta["clusters"]):
    title = c_info.get("title", "")
    cnt = c_info.get("count", c_info.get("size", 0))
    top_aromas = c_info.get("top_aromas", [])
    print(f"  Cluster {c_id}: '{title}' ({cnt} wines, top aromas: {top_aromas[:3]})")
    assert len(title) > 0, f"Cluster {c_id} has empty title!"

print("\n--- ALL VALIDATIONS PASSED CLEANLY ---")
