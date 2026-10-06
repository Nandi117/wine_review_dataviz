"""
Verify prototype against tests/test_neighbors.py requirements.
"""
import sys
from pathlib import Path
import numpy as np
import pytest

# Add current folder to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prototype_neighbors import (
    compute_sensory_twins,
    calculate_bezier_control_point,
    find_budget_dupes,
)

def test_prototype():
    print("Testing prototype on N=20 (small exact path)...")
    np.random.seed(42)
    embeddings = np.random.randn(20, 8).astype(np.float32)
    res = compute_sensory_twins(embeddings, k_neighbors=5)
    assert res.shape == (20, 5)
    assert res.dtype == np.uint32
    for i in range(20):
        assert i not in res[i]
        assert len(set(res[i])) == 5

    print("Testing prototype on N=3000 (PyNNDescent path)...")
    embeddings_large = np.random.randn(3000, 32).astype(np.float32)
    res_large = compute_sensory_twins(embeddings_large, k_neighbors=5)
    assert res_large.shape == (3000, 5)
    assert res_large.dtype == np.uint32
    for i in range(3000):
        assert i not in res_large[i]
        assert len(set(res_large[i])) == 5

    print("Testing batched fallback path...")
    res_batch = compute_sensory_twins(embeddings_large, k_neighbors=5, algorithm="batched", batch_size=1000)
    assert res_batch.shape == (3000, 5)
    assert res_batch.dtype == np.uint32
    for i in range(100):
        assert i not in res_batch[i]
        assert len(set(res_batch[i])) == 5

    print("Testing calculate_bezier_control_point...")
    p_src = (30.0, 10.0, 20.0)
    p_dst = (-20.0, 15.0, 35.0)
    cpx, cpy, cpz = calculate_bezier_control_point(p_src, p_dst, h_arch=18.0)
    import math
    mx = (p_src[0] + p_dst[0]) / 2.0
    mz = (p_src[2] + p_dst[2]) / 2.0
    mid_radius = math.sqrt(mx * mx + mz * mz)
    cp_radius = math.sqrt(cpx * cpx + cpz * cpz)
    assert cp_radius > mid_radius
    assert abs(cp_radius - (mid_radius + 18.0)) < 0.05

    print("Testing find_budget_dupes...")
    prices = np.array([50.0, 40.0, 60.0, 30.0, 20.0, 10.0], dtype=np.float32)
    neighbors = np.array([[1, 2, 3, 4, 5]], dtype=np.uint32)
    dupes = find_budget_dupes(0, prices, neighbors)
    # Wine 0 price is 50. Neighbors are 1 (40), 2 (60), 3 (30), 4 (20), 5 (10)
    # Cheaper are: 5 (10), 4 (20), 3 (30), 1 (40)
    expected_indices = [5, 4, 3, 1]
    actual_indices = [d[0] for d in dupes]
    assert actual_indices == expected_indices

    print("\nALL PROTOTYPE TESTS PASSED!")

if __name__ == '__main__':
    test_prototype()
