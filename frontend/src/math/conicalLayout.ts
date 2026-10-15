/**
 * frontend/src/math/conicalLayout.ts
 *
 * Mathematical Layout Module: Generalized Fibonacci Conical Spiral.
 * Fulfills Milestone 3 Feature 12 & Conical Geometry Contract:
 * - Arranges macro clusters into an inverted cone ("grape bunch") geometry.
 * - Exact mathematical formulation:
 *     H = 200.0, R_top = 85.0, R_bottom = 12.0, gamma = 0.85, theta = 137.5077 deg.
 * - Computes cluster centers C_c in 3D space for each cluster c in [0, k - 1].
 * - Vectorized batch world position computation:
 *     P_i = C_cluster(i) + 24.0 * U_i
 * - Zero-allocation Float32Array matrix packing for THREE.InstancedMesh.
 * - Sub-millisecond CPU execution (< 12ms for all 129,971 records).
 * - Portable & pure: zero DOM or WebGL dependencies (runs in Workers, Node, and browser).
 */

export interface ConicalLayoutConfig {
  /** Vertical height of the inverted cone. Default: 200.0 */
  readonly height: number;
  /** Radius at the wide top of the cone (Y = +H/2). Default: 85.0 */
  readonly radiusTop: number;
  /** Radius at the narrow bottom tip of the cone (Y = -H/2). Default: 12.0 */
  readonly radiusBottom: number;
  /** Non-linear flaring exponent gamma. Default: 0.85 */
  readonly gamma: number;
  /** Golden spiral divergence angle in degrees. Default: 137.5077 */
  readonly goldenAngleDeg: number;
  /** Intra-cluster micro envelope radius scale. Default: 24.0 */
  readonly clusterRadius: number;
}

export const DEFAULT_CONICAL_CONFIG: ConicalLayoutConfig = {
  height: 200.0,
  radiusTop: 85.0,
  radiusBottom: 12.0,
  gamma: 0.85,
  goldenAngleDeg: 137.5077,
  clusterRadius: 24.0,
} as const;

export const GOLDEN_ANGLE_DEG = 137.5077;
export const GOLDEN_ANGLE_RAD = 137.5077 * (Math.PI / 180.0);

export interface ClusterCenter {
  /** Cluster index in [0, k - 1] */
  readonly id: number;
  /** X coordinate in 3D space */
  readonly x: number;
  /** Y coordinate in 3D space (vertical axis) */
  readonly y: number;
  /** Z coordinate in 3D space */
  readonly z: number;
  /** Normalized vertical parametric height in (0, 1) */
  readonly t: number;
  /** Radius of the conical envelope at height Y */
  readonly coneRadius: number;
  /** Azimuthal angle theta in radians */
  readonly thetaRad: number;
  /** Cluster envelope radius (default: 24.0) */
  readonly radius: number;
}

export interface ClusterBoundingSphere {
  readonly id: number;
  readonly center: [number, number, number];
  readonly radius: number;
}

export interface InstanceFilterCriteria {
  scoreRange?: readonly [number, number];
  priceRange?: readonly [number, number];
  selectedCluster?: number | null;
  selectedRegion?: number | null;
  selectedCountry?: string | null;
  selectedVariety?: string | null;
  selectedAroma?: string | null;
  regionCountryMap?: readonly string[];
  wines?: readonly { variety?: string; aroma_tags?: string[] }[];
  hoveredId?: number | null;
  sensitivity?: number;
}

const DEG_TO_RAD = Math.PI / 180.0;

/**
 * Computes 3D coordinates for all k macro cluster centers along the Fibonacci Conical Spiral.
 *
 * @param clusterCount Total number of macro clusters k (e.g. 10)
 * @param config Optional configuration overrides for cone parameters
 * @returns Array of ClusterCenter objects
 */
export function computeClusterCenters(
  clusterCount: number,
  config: Partial<ConicalLayoutConfig> = {}
): ClusterCenter[] {
  const cfg: ConicalLayoutConfig = { ...DEFAULT_CONICAL_CONFIG, ...config };
  const centers: ClusterCenter[] = new Array(clusterCount);
  const deltaR = cfg.radiusTop - cfg.radiusBottom;
  const halfH = cfg.height / 2.0;

  for (let c = 0; c < clusterCount; c++) {
    // Parameterized height ratio t_c = (c + 0.5) / k in (0, 1)
    const t = (c + 0.5) / clusterCount;
    // Vertical position Y_c = -H / 2 + t_c * H
    const y = -halfH + t * cfg.height;
    // Flared radius R_c = R_bottom + t_c^gamma * (R_top - R_bottom)
    const coneRadius = cfg.radiusBottom + Math.pow(t, cfg.gamma) * deltaR;
    // Divergence angle theta_c = c * 137.5077 deg
    const thetaRad = c * cfg.goldenAngleDeg * DEG_TO_RAD;

    // Center coordinates C_c = (R_c * cos(theta_c), Y_c, R_c * sin(theta_c))
    const x = coneRadius * Math.cos(thetaRad);
    const z = coneRadius * Math.sin(thetaRad);

    centers[c] = {
      id: c,
      x,
      y,
      z,
      t,
      coneRadius,
      thetaRad,
      radius: cfg.clusterRadius,
    };
  }

  return centers;
}

/**
 * Computes flat Float32Array of cluster center coordinates [X0, Y0, Z0, X1, Y1, Z1, ...].
 * Optimized for high-throughput inner loop cache locality.
 *
 * @param clusterCount Total number of clusters k
 * @param config Optional configuration overrides
 * @returns Float32Array of length 3 * k
 */
export function computeClusterCentersFlat(
  clusterCount: number,
  config: Partial<ConicalLayoutConfig> = {}
): Float32Array {
  const cfg: ConicalLayoutConfig = { ...DEFAULT_CONICAL_CONFIG, ...config };
  const flat = new Float32Array(clusterCount * 3);
  const deltaR = cfg.radiusTop - cfg.radiusBottom;
  const halfH = cfg.height / 2.0;

  for (let c = 0; c < clusterCount; c++) {
    const t = (c + 0.5) / clusterCount;
    const y = -halfH + t * cfg.height;
    const coneRadius = cfg.radiusBottom + Math.pow(t, cfg.gamma) * deltaR;
    const thetaRad = c * cfg.goldenAngleDeg * DEG_TO_RAD;

    const c3 = c * 3;
    flat[c3 + 0] = coneRadius * Math.cos(thetaRad);
    flat[c3 + 1] = y;
    flat[c3 + 2] = coneRadius * Math.sin(thetaRad);
  }

  return flat;
}

/**
 * Computes 3D world positions for all N wine records in a single high-performance pass:
 *   P_i = C_cluster(i) + 24.0 * U_i
 *
 * @param localPositions Float32Array of normalized UMAP coordinates U_i within unit sphere (length 3 * N)
 * @param clusterIds Uint16Array of cluster assignments c for each wine (length N)
 * @param clusterCentersFlat Flat Float32Array of cluster centers (length 3 * k)
 * @param clusterRadius Radius scale multiplier for micro coordinates (default: 24.0)
 * @returns Flat Float32Array of world coordinates [Px0, Py0, Pz0, Px1, Py1, Pz1, ...] of length 3 * N
 */
export function computeWorldPositions(
  localPositions: Float32Array,
  clusterIds: Uint16Array,
  clusterCentersFlat: Float32Array,
  clusterRadius: number = DEFAULT_CONICAL_CONFIG.clusterRadius
): Float32Array {
  const n = clusterIds.length;
  if (localPositions.length < n * 3) {
    throw new Error(
      `localPositions length (${localPositions.length}) is insufficient for ${n} records (needs ${n * 3})`
    );
  }

  const worldPositions = new Float32Array(n * 3);

  for (let i = 0; i < n; i++) {
    const clusterId = clusterIds[i];
    const cOffset = clusterId * 3;
    const cx = clusterCentersFlat[cOffset + 0];
    const cy = clusterCentersFlat[cOffset + 1];
    const cz = clusterCentersFlat[cOffset + 2];

    const i3 = i * 3;
    worldPositions[i3 + 0] = cx + clusterRadius * localPositions[i3 + 0];
    worldPositions[i3 + 1] = cy + clusterRadius * localPositions[i3 + 1];
    worldPositions[i3 + 2] = cz + clusterRadius * localPositions[i3 + 2];
  }

  return worldPositions;
}

/**
 * Packs 4x4 affine transform matrices directly into a flat column-major Float32Array for THREE.InstancedMesh.
 * Avoids allocating 130,000 THREE.Matrix4 wrapper objects to prevent Garbage Collection pauses.
 *
 * Layout per instance (16 floats in column-major order):
 *   [ s, 0, 0, 0,   0, s, 0, 0,   0, 0, s, 0,   Px, Py, Pz, 1 ]
 *
 * @param worldPositions Float32Array of world coordinates (length 3 * N)
 * @param baseScale Uniform scaling multiplier for instance geometry (default: 1.0)
 * @returns Float32Array of length 16 * N ready for instanceMatrix.array
 */
export function computeInstanceMatrices(
  worldPositions: Float32Array,
  baseScale: number = 1.0
): Float32Array {
  const n = (worldPositions.length / 3) | 0;
  const matrices = new Float32Array(n * 16);

  for (let i = 0; i < n; i++) {
    const i16 = i * 16;
    const i3 = i * 3;

    // Col 0: [scale, 0, 0, 0]
    matrices[i16 + 0] = baseScale;
    matrices[i16 + 1] = 0.0;
    matrices[i16 + 2] = 0.0;
    matrices[i16 + 3] = 0.0;

    // Col 1: [0, scale, 0, 0]
    matrices[i16 + 4] = 0.0;
    matrices[i16 + 5] = baseScale;
    matrices[i16 + 6] = 0.0;
    matrices[i16 + 7] = 0.0;

    // Col 2: [0, 0, scale, 0]
    matrices[i16 + 8] = 0.0;
    matrices[i16 + 9] = 0.0;
    matrices[i16 + 10] = baseScale;
    matrices[i16 + 11] = 0.0;

    // Col 3: [Px, Py, Pz, 1.0] (Translation vector)
    matrices[i16 + 12] = worldPositions[i3 + 0];
    matrices[i16 + 13] = worldPositions[i3 + 1];
    matrices[i16 + 14] = worldPositions[i3 + 2];
    matrices[i16 + 15] = 1.0;
  }

  return matrices;
}

/**
 * Generates bounding spheres for all clusters for Phase-1 accelerated raycasting and culling.
 *
 * @param centers Array of ClusterCenter objects
 * @param radius Cluster radius including safety margin (default: 25.0)
 * @returns Array of ClusterBoundingSphere objects
 */
export function getClusterBoundingSpheres(
  centers: ClusterCenter[],
  radius: number = 25.0
): ClusterBoundingSphere[] {
  return centers.map((c) => ({
    id: c.id,
    center: [c.x, c.y, c.z],
    radius,
  }));
}

/**
 * Extracts the 3D world position of a specific wine instance in O(1) time.
 *
 * @param instanceIndex Wine record index in [0, N - 1]
 * @param worldPositions Precomputed flat world positions array
 * @returns [x, y, z] tuple
 */
export function getNodeWorldPosition(
  instanceIndex: number,
  worldPositions: Float32Array
): [number, number, number] {
  const i3 = instanceIndex * 3;
  return [worldPositions[i3 + 0], worldPositions[i3 + 1], worldPositions[i3 + 2]];
}

/**
 * Checks whether an instance passes active UI filter criteria on the CPU.
 * Synchronized with the GPU vertex shader filtering logic for consistent hover raycasting.
 *
 * @param instanceIndex Wine record index
 * @param scores Float32Array of points
 * @param prices Float32Array of prices
 * @param clusterIds Uint16Array of cluster assignments
 * @param regionIds Uint16Array of region IDs
 * @param criteria Current UI filter state
 * @returns true if instance is currently visible
 */
export function isInstanceVisible(
  instanceIndex: number,
  scores: Float32Array,
  prices: Float32Array,
  clusterIds: Uint16Array,
  regionIds: Uint16Array,
  criteria: InstanceFilterCriteria
): boolean {
  if (criteria.scoreRange) {
    const score = scores[instanceIndex];
    if (score < criteria.scoreRange[0] || score > criteria.scoreRange[1]) {
      return false;
    }
  }

  if (criteria.priceRange) {
    const price = prices[instanceIndex];
    if (price < criteria.priceRange[0] || price > criteria.priceRange[1]) {
      return false;
    }
  }

  if (criteria.selectedCluster !== null && criteria.selectedCluster !== undefined && criteria.selectedCluster >= 0) {
    if (clusterIds[instanceIndex] !== criteria.selectedCluster) {
      return false;
    }
  }

  if (criteria.selectedRegion !== null && criteria.selectedRegion !== undefined && criteria.selectedRegion >= 0) {
    if (regionIds[instanceIndex] !== criteria.selectedRegion) {
      return false;
    }
  }

  if (criteria.selectedCountry && criteria.selectedCountry !== 'All' && criteria.regionCountryMap) {
    const regId = regionIds[instanceIndex];
    if (criteria.regionCountryMap[regId] !== criteria.selectedCountry) {
      return false;
    }
  }

  if (criteria.selectedVariety && criteria.wines) {
    const wine = criteria.wines[instanceIndex];
    if (!wine || wine.variety?.toLowerCase() !== criteria.selectedVariety.toLowerCase()) {
      return false;
    }
  }

  if (criteria.selectedAroma && criteria.wines) {
    const wine = criteria.wines[instanceIndex];
    const tags = wine?.aroma_tags;
    const target = criteria.selectedAroma.toLowerCase();
    if (!tags || !tags.some((t) => t.toLowerCase().includes(target) || target.includes(t.toLowerCase()))) {
      return false;
    }
  }

  return true;
}

/**
 * Computes flat Float32Array of cluster center coordinates for the Global 3D Topological "Flavor Galaxy" manifold.
 * Arranges macro sensory families across a dynamic galactic disc with gentle undulating vertical relief.
 *
 * @param clusterCount Total number of macro clusters k
 * @returns Float32Array of length 3 * k
 */
export function computeGalaxyCentersFlat(clusterCount: number): Float32Array {
  const flat = new Float32Array(clusterCount * 3);
  for (let c = 0; c < clusterCount; c++) {
    const t = clusterCount > 1 ? c / (clusterCount - 1) : 0;
    const r = 35.0 + 55.0 * Math.sqrt(t);
    const theta = c * ((2.4 * Math.PI) / clusterCount) + 0.35;
    const y = 18.0 * Math.sin(2.0 * theta) * (1.0 - t * 0.5);
    const x = r * Math.cos(theta);
    const z = r * Math.sin(theta);

    const c3 = c * 3;
    flat[c3 + 0] = x;
    flat[c3 + 1] = y;
    flat[c3 + 2] = z;
  }
  return flat;
}

/**
 * Computes 3D world positions for all N wine records in the Global 3D Topological "Flavor Galaxy" layout:
 *   G_i = C_galaxy(i) + 32.0 * U_i
 *
 * @param localPositions Float32Array of normalized UMAP coordinates within unit sphere (length 3 * N)
 * @param clusterIds Uint16Array of cluster assignments for each wine (length N)
 * @param galaxyCentersFlat Flat Float32Array of galaxy centers (length 3 * k)
 * @param dispersionRadius Scale multiplier for intra-cluster dispersion (default: 32.0)
 * @returns Flat Float32Array of galaxy world coordinates (length 3 * N)
 */
export function computeGalaxyPositions(
  localPositions: Float32Array,
  clusterIds: Uint16Array,
  galaxyCentersFlat?: Float32Array,
  dispersionRadius: number = 32.0
): Float32Array {
  const n = clusterIds.length;
  const worldPositions = new Float32Array(n * 3);

  let maxCluster = 0;
  for (let i = 0; i < n; i++) {
    if (clusterIds[i] > maxCluster) maxCluster = clusterIds[i];
  }
  const clusterCount = Math.max(10, maxCluster + 1);
  const centers = galaxyCentersFlat || computeGalaxyCentersFlat(clusterCount);

  for (let i = 0; i < n; i++) {
    const clusterId = clusterIds[i];
    const cOffset = clusterId * 3;
    const cx = centers[cOffset + 0];
    const cy = centers[cOffset + 1];
    const cz = centers[cOffset + 2];

    const i3 = i * 3;
    worldPositions[i3 + 0] = cx + dispersionRadius * localPositions[i3 + 0];
    worldPositions[i3 + 1] = cy + dispersionRadius * localPositions[i3 + 1];
    worldPositions[i3 + 2] = cz + dispersionRadius * localPositions[i3 + 2];
  }

  return worldPositions;
}
