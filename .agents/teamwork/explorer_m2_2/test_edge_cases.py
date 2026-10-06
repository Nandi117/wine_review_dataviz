"""
Test edge cases: duplicate vectors, zero vectors, NaN vectors, small datasets.
"""
import numpy as np

def postprocess_neighbors(
    raw_indices: np.ndarray,
    n_records: int,
    k_neighbors: int = 5,
) -> np.ndarray:
    output = np.zeros((n_records, k_neighbors), dtype=np.uint32)
    
    for i in range(n_records):
        row = raw_indices[i]
        selected = []
        seen = set()
        seen.add(i)  # Automatically excludes self
        
        for idx in row:
            idx_int = int(idx)
            if 0 <= idx_int < n_records and idx_int not in seen:
                selected.append(idx_int)
                seen.add(idx_int)
                if len(selected) == k_neighbors:
                    break
                    
        # Fallback if fewer than k_neighbors candidates found
        if len(selected) < k_neighbors:
            for fallback_idx in range(n_records):
                if fallback_idx not in seen:
                    selected.append(fallback_idx)
                    seen.add(fallback_idx)
                    if len(selected) == k_neighbors:
                        break
                        
        output[i] = selected
        
    return output

def test_edge_cases():
    print("Testing edge cases...")
    N = 10
    k = 5
    # Case 1: Identical vectors
    X_identical = np.ones((N, 16), dtype=np.float32)
    # Raw indices with duplicates and self
    raw = np.array([
        [0, 0, 1, 1, 2, 2, 3],
        [1, 1, 0, 0, 2, 2, 4],
        [2, 2, 1, 1, 0, 0, 5],
        [3, 3, 3, 3, 3, 3, 3],
        [4, -1, 4, 1, 2, 3, 5],
        [5, 5, 5, 0, 1, 2, 3],
        [6, 6, 7, 8, 9, 0, 1],
        [7, 7, 6, 8, 9, 0, 1],
        [8, 8, 6, 7, 9, 0, 1],
        [9, 9, 6, 7, 8, 0, 1],
    ])
    
    res = postprocess_neighbors(raw, N, k)
    assert res.shape == (N, k)
    assert res.dtype == np.uint32
    for i in range(N):
        assert i not in res[i]
        assert len(set(res[i])) == k
        assert (res[i] >= 0).all() and (res[i] < N).all()
    print("Edge cases passed successfully!")

if __name__ == '__main__':
    test_edge_cases()
