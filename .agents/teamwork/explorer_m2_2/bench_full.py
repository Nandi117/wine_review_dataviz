"""
Benchmark on full N=129,971 scale.
"""
import time
import numpy as np

def run_bench():
    N = 129971
    D = 384
    print(f"Generating synthetic embeddings for N={N}, D={D}...")
    np.random.seed(42)
    X = np.random.randn(N, D).astype(np.float32)
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    X_norm = X / norms

    # 1. Test PyNNDescent
    print("\n--- Benchmarking PyNNDescent ---")
    try:
        import pynndescent
        t0 = time.time()
        # n_neighbors=6 (since 1 neighbor is self, we need 5 true neighbors)
        index = pynndescent.NNDescent(
            X_norm,
            metric="cosine",
            n_neighbors=10,  # collect 10 to safely filter self-loops and duplicates
            random_state=42,
            n_jobs=-1,
        )
        neighbor_indices = index.neighbor_graph[0]
        t_pynn = time.time() - t0
        print(f"PyNNDescent completed in {t_pynn:.2f}s. Shape: {neighbor_indices.shape}")
        
        # Test invariant extraction
        k = 5
        final_neighbors = np.zeros((N, k), dtype=np.uint32)
        for i in range(N):
            row = neighbor_indices[i]
            # filter self and deduplicate
            filtered = []
            for idx in row:
                if idx != i and idx not in filtered:
                    filtered.append(idx)
                if len(filtered) == k:
                    break
            # fallback if needed
            if len(filtered) < k:
                for candidate in range(N):
                    if candidate != i and candidate not in filtered:
                        filtered.append(candidate)
                    if len(filtered) == k:
                        break
            final_neighbors[i] = filtered
            
        print(f"Post-processing completed. Dtype: {final_neighbors.dtype}, shape: {final_neighbors.shape}")
        print("Verifying invariants on first 1000 items:")
        for i in range(1000):
            assert i not in final_neighbors[i]
            assert len(set(final_neighbors[i])) == 5
        print("Invariants passed successfully!")
    except Exception as e:
        print(f"PyNNDescent error: {e}")

if __name__ == '__main__':
    run_bench()
