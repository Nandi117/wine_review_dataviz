import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(".").resolve()))

from data_pipeline.embedding import compute_dense_embeddings
from data_pipeline.umap_model import compute_intra_cluster_umap, normalize_to_unit_sphere
from data_pipeline.neighbors import (
    compute_sensory_twins,
    _clean_and_deduplicate_neighbors,
    calculate_bezier_control_point,
    find_budget_dupes,
)
from data_pipeline.export_bin import (
    serialize_binary_payload,
    parse_binary_payload,
    calculate_offsets,
    calculate_file_size,
    build_region_encoding,
)

print("--- Testing Adversarial Edge Cases in Embedding ---")
# 1. Empty input
emb_empty = compute_dense_embeddings([])
assert emb_empty.shape == (0, 384)
assert emb_empty.dtype == np.float32

# 2. Single item
emb_single = compute_dense_embeddings(["Just one wine"])
assert emb_single.shape == (1, 384)
assert emb_single.dtype == np.float32
assert np.isclose(np.linalg.norm(emb_single[0]), 1.0)

# 3. None / NaN in texts
emb_nans = compute_dense_embeddings([None, "", "Valid description", np.nan, 12345])
assert emb_nans.shape == (5, 384)
assert emb_nans.dtype == np.float32
norms = np.linalg.norm(emb_nans, axis=1)
for i, n in enumerate(norms):
    assert np.isclose(n, 1.0, atol=1e-5), f"Sample {i} norm is {n}, not 1.0"

# 4. Duplicate texts
emb_dups = compute_dense_embeddings(["Identical wine description"] * 10)
assert emb_dups.shape == (10, 384)
for n in np.linalg.norm(emb_dups, axis=1):
    assert np.isclose(n, 1.0, atol=1e-5)

print("Embedding edge cases passed!")

print("--- Testing Adversarial Edge Cases in UMAP & Unit Sphere ---")
# 1. Massive outliers
coords_wild = np.array([
    [10000.0, -50000.0, 30000.0],
    [-20000.0, 40000.0, -10000.0],
    [0.0, 0.0, 0.0],
    [1.0, 1.0, 1.0],
], dtype=np.float32)
normed = normalize_to_unit_sphere(coords_wild, margin=0.95)
radii = np.linalg.norm(normed, axis=1)
assert np.max(radii) <= 0.95001, f"Max radius exceeded: {np.max(radii)}"
assert np.allclose(np.mean(normed, axis=0), 0.0, atol=1e-5)

# 2. NaN / Inf injection into normalize_to_unit_sphere
coords_corrupt = np.array([
    [np.nan, 1.0, 2.0],
    [np.inf, -np.inf, 0.0],
    [1.0, 2.0, 3.0],
], dtype=np.float32)
normed_corrupt = normalize_to_unit_sphere(coords_corrupt, margin=0.95)
assert np.all(np.isfinite(normed_corrupt))
assert np.max(np.linalg.norm(normed_corrupt, axis=1)) <= 0.95001

# 3. All identical points
coords_same = np.ones((10, 3), dtype=np.float32) * 5.0
normed_same = normalize_to_unit_sphere(coords_same)
assert np.all(normed_same == 0.0)

print("UMAP & Unit Sphere edge cases passed!")

print("--- Testing Adversarial Edge Cases in Neighbors ---")
# 1. Identical embeddings
emb_identical = np.ones((10, 384), dtype=np.float32) / math.sqrt(384)
twins_identical = compute_sensory_twins(emb_identical, k_neighbors=5, algorithm="exact")
assert twins_identical.shape == (10, 5)
assert twins_identical.dtype == np.uint32
for i in range(10):
    assert i not in twins_identical[i], f"Self loop in row {i}"
    assert len(set(twins_identical[i])) == 5, f"Duplicates in row {i}"

# 2. Minimum possible sample size: N = 6 with k = 5
emb_6 = np.random.randn(6, 16).astype(np.float32)
twins_6 = compute_sensory_twins(emb_6, k_neighbors=5, algorithm="exact")
for i in range(6):
    assert i not in twins_6[i]
    assert len(set(twins_6[i])) == 5

# 3. Corrupt raw candidates in _clean_and_deduplicate_neighbors
raw_candidates = np.array([
    [0, 0, 0, 0, 0, -1, 999],  # All self or out of bounds for i=0
    [1, 2, 2, 3, 3, 4, 5],     # Self (1) and duplicates
    [0, 1, 3, 4, 5, 2, 1],
    [0, 1, 2, 4, 5, 3, 2],
    [0, 1, 2, 3, 5, 4, 3],
    [0, 1, 2, 3, 4, 5, 4],
], dtype=np.int64)
cleaned = _clean_and_deduplicate_neighbors(raw_candidates, n_records=6, k_neighbors=5)
for i in range(6):
    assert i not in cleaned[i], f"Self loop for i={i}"
    assert len(set(cleaned[i])) == 5, f"Duplicates for i={i}: {cleaned[i]}"
    assert np.all(cleaned[i] >= 0) and np.all(cleaned[i] < 6)

print("Neighbors edge cases passed!")

print("--- Testing Bezier Control Point Geometry ---")
# Midpoint at origin (symmetric opposite points)
p_s = (10.0, 0.0, 10.0)
p_t = (-10.0, 0.0, -10.0)
cpx, cpy, cpz = calculate_bezier_control_point(p_s, p_t, h_arch=18.0)
assert math.isfinite(cpx) and math.isfinite(cpz)
print("Bezier spline edge cases passed!")

print("--- Testing Binary Serialization Invariants ---")
# Serialize and unpack minimal valid payload
N = 7
pos = np.random.randn(N, 3).astype(np.float32)
scores = np.random.uniform(80, 100, N).astype(np.float32)
prices = np.random.uniform(10, 100, N).astype(np.float32)
clusters = np.random.randint(0, 5, N).astype(np.uint16)
regions = np.random.randint(0, 10, N).astype(np.uint16)
twins = np.zeros((N, 5), dtype=np.uint32)
for i in range(N):
    cands = [x for x in range(N) if x != i]
    twins[i] = np.random.choice(cands, size=5, replace=False)

payload = serialize_binary_payload(pos, scores, prices, clusters, regions, twins, cluster_count=5)
assert len(payload) == 64 + 44 * N

hdr, u_pos, u_scores, u_prices, u_clusters, u_regions, u_twins = parse_binary_payload(payload)
assert hdr["record_count"] == N
assert hdr["cluster_count"] == 5
assert np.max(np.abs(pos - u_pos)) < 1e-6
assert np.array_equal(twins, u_twins)

print("ALL ADVERSARIAL STRESS TESTS COMPLETED SUCCESSFULLY!")
