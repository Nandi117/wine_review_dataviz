"""
Test small N behavior and dual-strategy dispatch.
"""
import time
import numpy as np
from sklearn.metrics.pairwise import cosine_distances

def compute_twins_exact(embeddings: np.ndarray, k_neighbors: int = 5) -> np.ndarray:
    n = len(embeddings)
    assert n > k_neighbors, f"Sample size {n} must be greater than k={k_neighbors}"
    
    # Calculate pairwise cosine distances
    dist = cosine_distances(embeddings, embeddings)
    np.fill_diagonal(dist, np.inf)
    
    # Sort smallest distances
    sorted_idx = np.argsort(dist, axis=1)[:, :k_neighbors]
    return sorted_idx.astype(np.uint32)

def test():
    embeddings = np.random.randn(20, 8).astype(np.float32)
    t0 = time.time()
    res = compute_twins_exact(embeddings, 5)
    t_exact = time.time() - t0
    print(f"Exact on N=20: {t_exact*1000:.3f} ms, res shape: {res.shape}, dtype: {res.dtype}")
    assert res.shape == (20, 5)
    assert res.dtype == np.uint32
    for i in range(20):
        assert i not in res[i]
        assert len(set(res[i])) == 5

if __name__ == '__main__':
    test()
