/**
 * frontend/src/types/wine.ts
 *
 * Core TypeScript definitions and binary format contracts for the
 * Wine Review 3D WebGL Visualization Dashboard.
 *
 * Fully adheres to:
 * - 64-byte binary header contract (PROJECT.md lines 116-133)
 * - export_bin.py serialization layout (little-endian, 4-byte aligned)
 * - Companion JSON metadata schema (clusters, regions, wines)
 * - Verbatim module syntax and erasable syntax rules (TypeScript 6 / React 19)
 */

// ============================================================================
// Authoritative Binary Format Constants
// ============================================================================

/** Magic number 0x454E4957 ('WINE' in little-endian ASCII) */
export const MAGIC_NUMBER = 0x454E4957;

/** Authoritative binary schema version */
export const SCHEMA_VERSION = 1;

/** Fixed 64-byte binary header size */
export const HEADER_SIZE = 64;

/** Total byte size per record across all columnar sections (12+4+4+2+2+20 = 44) */
export const BYTES_PER_RECORD = 44;

/** Fixed nearest neighbor twin count */
export const K_NEIGHBORS = 5;

// ============================================================================
// Binary Header & Columnar Arrays Contracts
// ============================================================================

/**
 * 64-byte little-endian header layout read from the beginning of wine_data.bin.
 */
export interface BinaryHeader {
  /** File magic number (must equal MAGIC_NUMBER 0x454E4957) */
  magic: number;
  /** Schema version (must equal SCHEMA_VERSION 1) */
  version: number;
  /** Total record count N (e.g. 129,971) */
  recordCount: number;
  /** Number of macro clusters k (e.g. 10) */
  clusterCount: number;
  /** Number of precomputed nearest neighbors per record (5) */
  kNeighbors: number;
  /** Feature flags bitfield (reserved, currently 0) */
  flags: number;
  /** Byte offset to positions section (strictly 64) */
  offsetPositions: number;
  /** Byte offset to scores section (64 + 12*N) */
  offsetScores: number;
  /** Byte offset to prices section (64 + 16*N) */
  offsetPrices: number;
  /** Byte offset to cluster IDs section (64 + 20*N) */
  offsetClusters: number;
  /** Byte offset to region IDs section (64 + 22*N) */
  offsetRegions: number;
  /** Byte offset to neighbor indices section (64 + 24*N, 4-byte aligned) */
  offsetNeighbors: number;
}

/**
 * Zero-copy TypedArray views pointing into the transferred wine_data.bin ArrayBuffer.
 */
export interface WineDataArrays {
  /**
   * Flat 3D micro coordinates inside unit sphere (||r|| <= 1.0).
   * Shape: (3 * N) -> [x0, y0, z0, x1, y1, z1, ...]
   */
  positions: Float32Array;

  /**
   * Wine review points (80 to 100).
   * Shape: (N) -> [points0, points1, ...]
   */
  scores: Float32Array;

  /**
   * Imputed wine prices in USD (>= 4.0).
   * Shape: (N) -> [price0, price1, ...]
   */
  prices: Float32Array;

  /**
   * Macro cluster ID assignments (0 to k - 1).
   * Shape: (N) -> [cluster0, cluster1, ...]
   */
  clusters: Uint16Array;
  clusterIds?: Uint16Array;

  /**
   * Geographic region ID assignments (0 to numRegions - 1).
   * Shape: (N) -> [region0, region1, ...]
   */
  regions: Uint16Array;
  regionIds?: Uint16Array;

  /**
   * Precomputed top-5 nearest neighbor record indices.
   * Shape: (5 * N) -> [rec0_nb0, rec0_nb1, ..., rec1_nb0, ...]
   */
  neighbors: Uint32Array;
}

// ============================================================================
// Companion JSON Metadata Contracts (/wine_meta.json)
// ============================================================================

/**
 * Metadata profile for an individual macro cluster.
 */
export interface ClusterMeta {
  /** Cluster integer ID (0 to k - 1) */
  id: number;
  /** Short or formatted cluster name */
  name: string;
  /** Display title for UI presentation */
  title?: string;
  /** Sommelier color hex string reflecting key aromas and sensory profile */
  color?: string;
  /** Dominant grape variety in this cluster */
  grape_variety_dominant?: string;
  /** Wine classification type (e.g. "Reds", "Whites", "Sparkling") */
  dominant_type?: string;
  /** Top characteristic aroma descriptors identified via TF-IDF */
  aromas_top?: string[];
  /** Mean review score for wines in this cluster */
  avg_points?: number;
  /** Median review score */
  median_points?: number;
  /** Mean bottle price in USD */
  avg_price?: number;
  /** Median bottle price in USD */
  median_price?: number;
  /** Number of wines belonging to this cluster */
  count?: number;
  /** Cluster population percentage of total dataset */
  percentage?: number;
}

/**
 * Geographic region lookup entry.
 */
export interface RegionMeta {
  /** Unique region ID (0 to numRegions - 1) */
  id: number;
  /** Producing country */
  country: string;
  /** Province or state */
  province: string;
  /** Specific appellation or region */
  region_1: string;
}

/**
 * Detailed wine review metadata record.
 */
export interface WineDetail {
  /** Record index ID (0 to N - 1) */
  id: number;
  /** Full wine review title */
  title: string;
  /** Producer winery */
  winery: string;
  /** Grape variety */
  variety: string;
  /** Review score (80 - 100) */
  points: number;
  /** Price in USD */
  price: number;
  /** Macro cluster ID assignment */
  cluster_id: number;
  /** Geographic region ID assignment */
  region_id: number;
  /** Raw review tasting note text */
  description: string;
  /** Aroma lexicon wheel descriptors matched in review */
  aroma_tags: string[];
  /** Grounded sommelier palate structure traits */
  palate?: {
    acidity?: string;
    tannins?: string;
    body?: string;
    oak?: string;
  };
  structure?: {
    acidity?: string;
    tannins?: string;
    body?: string;
    oak?: string;
  };
}

/**
 * Full companion JSON metadata payload structure from /wine_meta.json.
 */
export interface WineMetadata {
  /** Schema version */
  version: number;
  /** Total records N (129,971) */
  record_count: number;
  /** Macro cluster count k (10) */
  cluster_count: number;
  /** Array of k macro cluster summaries */
  clusters: ClusterMeta[];
  /** Array of geographic region entries */
  regions: RegionMeta[];
  /** Full wine review details lookup table (length N) */
  wines: WineDetail[];
}

// ============================================================================
// Unified Dataset & Summary Statistics
// ============================================================================

/**
 * Summary metrics of the active dataset.
 */
export interface DatasetStats {
  minScore: number;
  maxScore: number;
  minPrice: number;
  maxPrice: number;
  totalWines: number;
  clusterCount: number;
  regionCount: number;
}

/**
 * Comprehensive dataset model ready for 3D R3F rendering and UI consumption.
 */
export interface WineDataset {
  header: BinaryHeader;
  buffer: ArrayBuffer;
  positions: Float32Array;
  scores: Float32Array;
  prices: Float32Array;
  clusters: Uint16Array;
  clusterIds?: Uint16Array;
  regions: Uint16Array;
  regionIds?: Uint16Array;
  neighbors: Uint32Array;
  meta: WineMetadata;
  stats: DatasetStats;
}

// ============================================================================
// Interactive UI & Filtering Contracts
// ============================================================================

/**
 * Real-time filter state for UI controls and GPU vertex shader uniforms.
 */
export interface FilterState {
  /** Active [minScore, maxScore] range (e.g. [80, 100]) */
  scoreRange: [number, number];
  /** Active [minPrice, maxPrice] range (e.g. [4, 500]) */
  priceRange: [number, number];
  /** Filter by single macro cluster ID (null indicates all clusters) */
  selectedClusterId: number | null;
  /** Filter by single region ID (null indicates all regions) */
  selectedRegionId: number | null;
  /** Filter by producing country (null indicates all countries) */
  selectedCountry: string | null;
  /** Substring search query against title, winery, and variety */
  searchQuery: string;
  /** Toggle selective bloom glow on top-tier wines (points >= 92) */
  highScoreOnly: boolean;
  /** Filter by specific grape variety (null indicates all varieties) */
  selectedVariety?: string | null;
  /** Filter by specific sommelier aroma descriptor (null indicates all aromas) */
  selectedAroma?: string | null;
}

/**
 * Default baseline filter state.
 */
export const DEFAULT_FILTER_STATE: FilterState = {
  scoreRange: [80, 100],
  priceRange: [4, 3300],
  selectedClusterId: null,
  selectedRegionId: null,
  selectedCountry: null,
  searchQuery: '',
  highScoreOnly: false,
  selectedVariety: null,
  selectedAroma: null,
};

// ============================================================================
// Conical Geometry & Scene Contracts (Milestone 3 & 4)
// ============================================================================

/**
 * 3D Visualization layout mode:
 * - 'bunch': Iconic Inverted Fibonacci Conical Spiral ("Grape Bunch" macro clusters)
 * - 'galaxy': Global Continuous 3D Topological Manifold ("Flavor Galaxy" landscape)
 */
export type LayoutMode = 'bunch' | 'galaxy';

/**
 * Conical spiral macro cluster geometry positioning in world space.
 */
export interface ClusterGeometryInfo {
  id: number;
  center: [number, number, number];
  radius: number;
  color: [number, number, number];
  label: string;
}

/**
 * Hovered wine instance raycast payload.
 */
export interface HoveredWineInfo {
  /** Instance index (0 to N - 1) */
  index: number;
  /** Calculated 3D world position [x, y, z] */
  worldPosition: [number, number, number];
  /** Review score */
  score: number;
  /** Price in USD */
  price: number;
  /** Cluster ID */
  clusterId: number;
  /** Region ID */
  regionId: number;
  /** Precomputed top 5 nearest neighbor indices */
  neighborIndices: number[];
  /** Detailed metadata record (if loaded) */
  wineDetail?: WineDetail;
}

// ============================================================================
// Web Worker Messaging Protocol
// ============================================================================

/**
 * Inbound messages sent from main thread to binaryLoader.worker.ts.
 */
export type WorkerRequest =
  | {
      type: 'LOAD_DATA';
      binUrl?: string;
      metaUrl?: string;
    }
  | {
      type: 'CANCEL';
    };

/**
 * Pipeline progress stages during worker loading.
 */
export type LoaderStage =
  | 'IDLE'
  | 'FETCHING_BIN'
  | 'PARSING_BIN'
  | 'FETCHING_META'
  | 'PARSING_META'
  | 'READY'
  | 'ERROR';

/**
 * Outbound messages posted from binaryLoader.worker.ts to main thread.
 */
export type WorkerResponse =
  | {
      type: 'PROGRESS';
      stage: LoaderStage;
      progress: number;
      message: string;
    }
  | {
      type: 'BINARY_READY';
      header: BinaryHeader;
      buffer: ArrayBuffer;
      positions: Float32Array;
      scores: Float32Array;
      prices: Float32Array;
      clusters: Uint16Array;
      regions: Uint16Array;
      neighbors: Uint32Array;
    }
  | {
      type: 'META_READY';
      meta: WineMetadata;
    }
  | {
      type: 'COMPLETE';
      header: BinaryHeader;
      buffer: ArrayBuffer;
      positions: Float32Array;
      scores: Float32Array;
      prices: Float32Array;
      clusters: Uint16Array;
      regions: Uint16Array;
      neighbors: Uint32Array;
      meta: WineMetadata;
      stats: DatasetStats;
    }
  | {
      type: 'ERROR';
      error: string;
    };

// ============================================================================
// Standalone Validation & View Instantiation Helpers
// ============================================================================

/**
 * Decodes and validates the authoritative 64-byte binary header from an ArrayBuffer.
 */
export function parseBinaryHeader(buffer: ArrayBuffer): BinaryHeader {
  if (buffer.byteLength < HEADER_SIZE) {
    throw new Error(
      `Buffer size (${buffer.byteLength} bytes) is too small for the required ${HEADER_SIZE}-byte header.`
    );
  }

  const u32 = new Uint32Array(buffer, 0, 16);
  const magic = u32[0];
  const version = u32[1];
  const recordCount = u32[2];
  const clusterCount = u32[3];
  const kNeighbors = u32[4];
  const flags = u32[5];
  const offsetPositions = u32[6];
  const offsetScores = u32[7];
  const offsetPrices = u32[8];
  const offsetClusters = u32[9];
  const offsetRegions = u32[10];
  const offsetNeighbors = u32[11];

  if (magic !== MAGIC_NUMBER) {
    throw new Error(
      `Invalid binary magic: expected 0x${MAGIC_NUMBER.toString(16).toUpperCase()} ('WINE'), received 0x${magic.toString(16).toUpperCase()}`
    );
  }

  if (version !== SCHEMA_VERSION) {
    throw new Error(
      `Unsupported schema version: expected ${SCHEMA_VERSION}, received ${version}`
    );
  }

  const expectedTotalBytes = HEADER_SIZE + BYTES_PER_RECORD * recordCount;
  if (buffer.byteLength !== expectedTotalBytes) {
    throw new Error(
      `Buffer size mismatch: expected exactly ${expectedTotalBytes} bytes (64 + 44 * ${recordCount}), received ${buffer.byteLength} bytes`
    );
  }

  // Verify alignment invariant: 4-byte alignment for 32-bit types, 2-byte alignment for 16-bit
  if (offsetPositions % 4 !== 0) throw new Error(`offsetPositions (${offsetPositions}) is not 4-byte aligned`);
  if (offsetScores % 4 !== 0) throw new Error(`offsetScores (${offsetScores}) is not 4-byte aligned`);
  if (offsetPrices % 4 !== 0) throw new Error(`offsetPrices (${offsetPrices}) is not 4-byte aligned`);
  if (offsetClusters % 2 !== 0) throw new Error(`offsetClusters (${offsetClusters}) is not 2-byte aligned`);
  if (offsetRegions % 2 !== 0) throw new Error(`offsetRegions (${offsetRegions}) is not 2-byte aligned`);
  if (offsetNeighbors % 4 !== 0) throw new Error(`offsetNeighbors (${offsetNeighbors}) is not 4-byte aligned`);

  return {
    magic,
    version,
    recordCount,
    clusterCount,
    kNeighbors,
    flags,
    offsetPositions,
    offsetScores,
    offsetPrices,
    offsetClusters,
    offsetRegions,
    offsetNeighbors,
  };
}

/**
 * Instantiates zero-copy TypedArray views directly over an ArrayBuffer given a parsed header.
 */
export function createDatasetViews(
  buffer: ArrayBuffer,
  header: BinaryHeader
): WineDataArrays {
  const clusters = new Uint16Array(buffer, header.offsetClusters, header.recordCount);
  const regions = new Uint16Array(buffer, header.offsetRegions, header.recordCount);
  return {
    positions: new Float32Array(buffer, header.offsetPositions, header.recordCount * 3),
    scores: new Float32Array(buffer, header.offsetScores, header.recordCount),
    prices: new Float32Array(buffer, header.offsetPrices, header.recordCount),
    clusters,
    clusterIds: clusters,
    regions,
    regionIds: regions,
    neighbors: new Uint32Array(buffer, header.offsetNeighbors, header.recordCount * header.kNeighbors),
  };
}

/**
 * Computes summary dataset statistics from loaded arrays.
 */
export function computeDatasetStats(
  scores: Float32Array,
  prices: Float32Array,
  clusterCount: number,
  regionCount: number
): DatasetStats {
  const n = scores.length;
  let minScore = Infinity;
  let maxScore = -Infinity;
  let minPrice = Infinity;
  let maxPrice = -Infinity;

  for (let i = 0; i < n; i++) {
    const s = scores[i];
    const p = prices[i];
    if (s < minScore) minScore = s;
    if (s > maxScore) maxScore = s;
    if (p < minPrice) minPrice = p;
    if (p > maxPrice) maxPrice = p;
  }

  return {
    minScore: minScore === Infinity ? 80 : minScore,
    maxScore: maxScore === -Infinity ? 100 : maxScore,
    minPrice: minPrice === Infinity ? 4 : minPrice,
    maxPrice: maxPrice === -Infinity ? 100 : maxPrice,
    totalWines: n,
    clusterCount,
    regionCount,
  };
}
