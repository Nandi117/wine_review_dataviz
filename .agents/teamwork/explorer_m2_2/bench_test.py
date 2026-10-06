"""
Benchmark nearest neighbor search options for N=130,000 and d=384.
"""
import time
import numpy as np

def run_bench():
    print("Generating synthetic embeddings...")
    np.random.seed(42)
    # Test first on N=20,000 to measure scaling, then N=130,000
    for N in [5000, 20000]:
        D = 384
        X = np.random.randn(N, D).astype(np.float32)
        # Normalize to unit sphere (L2 norm)
        norms = np.linalg.norm(X, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        X_norm = X / norms

        print(f"\n--- Testing N={N}, D={D} ---")

        # 1. Batched exact dot product
        t0 = time.time()
        batch_size = 2000
        k = 5
        result_indices = np.zeros((N, k), dtype=np.uint32)

        for start_idx in range(0, N, batch_size):
            end_idx = min(start_idx + batch_size, N)
            batch = X_norm[start_idx:end_idx]  # (B, D)
            # Dot product: (B, N)
            sim = np.dot(batch, X_norm.T)
            # Exclude self-loop by setting diagonal to -infinity
            # For each row i in batch (global index start_idx + i)
            for i in range(end_idx - start_idx):
                global_i = start_idx + i
                sim[i, global_i] = -np.inf
            
            # Find top-k highest similarity using argpartition
            # top k items: partition at -k
            top_k_part = np.argpartition(sim, -k, axis=1)[:, -k:]
            # Sort within top k
            row_indices = np.arange(end_idx - start_idx)[:, None]
            part_sims = sim[row_indices, top_k_part]
            sorted_order = np.argsort(-part_sims, axis=1)
            final_top_k = np.take_along_axis(top_k_part, sorted_order, axis=1)
            result_indices[start_idx:end_idx] = final_top_k.astype(np.uint32)

        t_batch = time.time() - t0
        print(f"Batched exact dot product (batch={batch_size}): {t_batch:.3f}s")
        # Check invariants
        assert result_indices.shape == (N, k)
        assert result_indices.dtype == np.uint32
        for i in range(min(N, 100)):
            assert i not in result_indices[i]
            assert len(set(result_indices[i])) == k

        # 2. PyNNDescent
        try:
            import pynndescent
            t0 = time.time()
            index = pynndescent.NNDescent(X_norm, metric='cosine', n_neighbors=k+1, random_state=42)
            # neighbor_graph[0] has shape (N, k+1)
            nn_indices = index.neighbor_graph[0]
            t_pynn = time.time() - t0
            print(f"PyNNDescent: {t_pynn:.3f}s")
        except Exception as e:
            print(f"PyNNDescent failed: {e}")

if __name__ == '__main__':
    run_bench()
