"""
data_pipeline

3D WebGL Wine Review Data Visualization ML Pipeline Core.
Exposes data ingestion, aroma lexicon NLP extraction, dynamic macro clustering,
dense embeddings, 3D UMAP micro coordinates, sensory twins nearest neighbors,
and zero-parse binary serialization APIs.
"""

from data_pipeline.clustering import (
    ClusteringConfig,
    ClusterProfile,
    auto_label_clusters,
    classify_wine_category,
    evaluate_optimal_k,
    extract_cluster_aromas,
    fit_macro_clusters,
    generate_cluster_profiles,
    run_macro_clustering,
    synthesize_cluster_title,
)
from data_pipeline.config import (
    CLUSTERING_RANDOM_STATE,
    DEFAULT_K_CLUSTERS,
    DEFAULT_PRICE_FALLBACK,
    HEADER_SIZE,
    K_MAX,
    K_MIN,
    K_NEIGHBORS,
    MAGIC_NUMBER,
    OUTPUT_BIN_PATH,
    OUTPUT_META_PATH,
    PROJECT_ROOT,
    RAW_DATA_PATH,
    RECORD_COUNT,
    SCHEMA_VERSION,
)
from data_pipeline.embedding import (
    DEFAULT_AROMA_WEIGHT,
    DEFAULT_EMBEDDING_DIM,
    DEFAULT_MAX_FEATURES,
    compute_dense_embeddings,
    extract_wine_embeddings,
)
from data_pipeline.export_bin import (
    BYTES_PER_RECORD,
    build_companion_metadata,
    build_region_encoding,
    calculate_file_size,
    calculate_offsets,
    export_binary_file,
    export_companion_metadata_json,
    load_binary_file,
    load_companion_metadata_json,
    parse_binary_payload,
    serialize_binary_payload,
)
from data_pipeline.ingest import (
    impute_missing_prices,
    load_raw_data,
    sanitize_text,
)
from data_pipeline.lexicon import (
    AROMA_LEXICON,
    AROMA_VOCABULARY,
    TERM_TO_FAMILY,
    batch_extract_aroma_tags,
    build_aroma_vectorizer,
    extract_aroma_bigrams,
    extract_aroma_matrix,
    get_aroma_profile,
)
from data_pipeline.neighbors import (
    calculate_bezier_control_point,
    compute_sensory_twins,
    compute_twin_similarities,
    find_budget_dupes,
)
from data_pipeline.umap_model import (
    compute_intra_cluster_umap,
    normalize_to_unit_sphere,
)

__all__ = [
    # Config
    "PROJECT_ROOT",
    "MAGIC_NUMBER",
    "SCHEMA_VERSION",
    "HEADER_SIZE",
    "K_NEIGHBORS",
    "DEFAULT_K_CLUSTERS",
    "RECORD_COUNT",
    "DEFAULT_PRICE_FALLBACK",
    "K_MIN",
    "K_MAX",
    "CLUSTERING_RANDOM_STATE",
    "RAW_DATA_PATH",
    "OUTPUT_BIN_PATH",
    "OUTPUT_META_PATH",
    # Ingest
    "sanitize_text",
    "impute_missing_prices",
    "load_raw_data",
    # Lexicon
    "AROMA_LEXICON",
    "AROMA_VOCABULARY",
    "TERM_TO_FAMILY",
    "extract_aroma_bigrams",
    "build_aroma_vectorizer",
    "extract_aroma_matrix",
    "batch_extract_aroma_tags",
    "get_aroma_profile",
    # Embedding
    "DEFAULT_EMBEDDING_DIM",
    "DEFAULT_MAX_FEATURES",
    "DEFAULT_AROMA_WEIGHT",
    "compute_dense_embeddings",
    "extract_wine_embeddings",
    # Clustering
    "ClusteringConfig",
    "ClusterProfile",
    "evaluate_optimal_k",
    "fit_macro_clusters",
    "auto_label_clusters",
    "classify_wine_category",
    "synthesize_cluster_title",
    "extract_cluster_aromas",
    "generate_cluster_profiles",
    "run_macro_clustering",
    # UMAP Model
    "compute_intra_cluster_umap",
    "normalize_to_unit_sphere",
    # Neighbors
    "compute_sensory_twins",
    "calculate_bezier_control_point",
    "find_budget_dupes",
    "compute_twin_similarities",
    # Export Bin
    "BYTES_PER_RECORD",
    "calculate_offsets",
    "calculate_file_size",
    "serialize_binary_payload",
    "parse_binary_payload",
    "export_binary_file",
    "load_binary_file",
    "build_region_encoding",
    "build_companion_metadata",
    "export_companion_metadata_json",
    "load_companion_metadata_json",
]
