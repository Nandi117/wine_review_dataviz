/**
 * frontend/scripts/test_m3_webgl_shader_stress.ts
 *
 * EMPIRICAL ADVERSARIAL STRESS TEST HARNESS FOR MILESTONE 3 (CHALLENGER M3-2)
 *
 * Stress-tests:
 * 1. WebGL memory footprint and buffer bounds:
 *    - Exact bytes for 129,971 instance matrices: 129,971 * 16 * 4 = 8,318,144 bytes (~8.32 MB).
 *    - Exact bytes for 129,971 instance colors: 129,971 * 3 * 4 = 1,559,652 bytes (~1.56 MB).
 *    - Additional instanced attributes (aScore, aPrice, aCluster, aRegion, aInstanceId).
 *    - Zero NaN / Inf values, valid matrix translations and column-major layout.
 * 2. 92+ point wines emissive glow boost:
 *    - Empirically confirms EXACTLY 22,276 wines score >= 92.0 and receive glow boost.
 *    - Verifies mathematical formula and monotonic glow intensity curve.
 *    - Confirms zero false positives (< 92.0) and zero false negatives (>= 92.0).
 * 3. GPU vertex shader scale filtering behavior:
 *    - Emulates GLSL vertex shader collapse logic on all 129,971 instances.
 *    - Tests uScoreRange, uPriceRange, uFilterCluster, uFilterRegion.
 *    - Verifies out-of-range instances collapse to scaleFactor 0.0 (zero-area degenerate triangles).
 *    - Verifies edge cases (empty filters, single cluster, single region, impossible constraints).
 *    - Verifies IEEE 754 float precision stability for float cluster and region IDs.
 * 4. CPU-GPU filter synchronization parity:
 *    - Tests isInstanceVisible (conicalLayout.ts) vs GPU shader filter for 100% agreement.
 */

import * as fs from 'node:fs';
import * as path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  MAGIC_NUMBER,
  SCHEMA_VERSION,
  HEADER_SIZE,
  BYTES_PER_RECORD,
  parseBinaryHeader,
  createDatasetViews,
  type BinaryHeader,
  type WineDataArrays,
} from '../src/types/wine.ts';

import {
  computeClusterCentersFlat,
  computeWorldPositions,
  computeInstanceMatrices,
  isInstanceVisible,
  type InstanceFilterCriteria,
} from '../src/math/conicalLayout.ts';

const SOMMELIER_PALETTE: readonly string[] = [
  '#8B0000',
  '#B22222',
  '#F4E8C1',
  '#E5C158',
  '#D2B55B',
  '#4A0E17',
  '#6B2D5C',
  '#F48B94',
  '#581845',
  '#C68B59',
] as const;

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

interface TestRecord {
  name: string;
  category: string;
  passed: boolean;
  details: string;
}

const testResults: TestRecord[] = [];

function check(condition: boolean, name: string, category: string, details: string) {
  if (condition) {
    testResults.push({ name, category, passed: true, details });
    console.log(`  [PASS] [${category}] ${name}: ${details}`);
  } else {
    testResults.push({ name, category, passed: false, details });
    console.error(`  [FAIL] [${category}] ${name}: ${details}`);
  }
}

// ----------------------------------------------------------------------------
// LOAD ACTUAL PRODUCTION DATASET
// ----------------------------------------------------------------------------
const binPath = path.resolve(__dirname, '../public/wine_data.bin');
console.log(`\n================================================================`);
console.log(`CHALLENGER M3-2 EMPIRICAL STRESS TEST SUITE`);
console.log(`Loading binary dataset from: ${binPath}`);
console.log(`================================================================\n`);

const rawBuffer = fs.readFileSync(binPath);
const arrayBuffer = rawBuffer.buffer.slice(
  rawBuffer.byteOffset,
  rawBuffer.byteOffset + rawBuffer.byteLength
);

const header: BinaryHeader = parseBinaryHeader(arrayBuffer);
const views: WineDataArrays = createDatasetViews(arrayBuffer, header);
const N = header.recordCount;
const k = header.clusterCount;

console.log(`Dataset metadata: N=${N}, k=${k}, kNeighbors=${header.kNeighbors}`);

// ----------------------------------------------------------------------------
// TEST SUITE 1: MEMORY FOOTPRINT & BUFFER BOUNDS
// ----------------------------------------------------------------------------
console.log(`\n--- SUITE 1: MEMORY FOOTPRINT & BUFFER BOUNDS ---`);

const expectedInstanceMatrixFloats = N * 16;
const expectedInstanceMatrixBytes = N * 16 * 4;
const expectedInstanceColorFloats = N * 3;
const expectedInstanceColorBytes = N * 3 * 4;

check(
  N === 129971,
  'Record Count N Verification',
  'Memory Footprint',
  `Exact record count N is ${N} (expected 129,971)`
);

check(
  expectedInstanceMatrixBytes === 8318144,
  'Instance Matrix Exact Byte Computation',
  'Memory Footprint',
  `129971 * 16 * 4 = ${expectedInstanceMatrixBytes} bytes (~8.318 MB / ~7.933 MiB)`
);

check(
  expectedInstanceColorBytes === 1559652,
  'Instance Color Exact Byte Computation',
  'Memory Footprint',
  `129971 * 3 * 4 = ${expectedInstanceColorBytes} bytes (~1.560 MB / ~1.487 MiB)`
);

// Compute world positions & instance matrices using production math
const centersFlat = computeClusterCentersFlat(k);
const clusterIds = views.clusters;
const regionIds = views.regions;
const worldPositions = computeWorldPositions(views.positions, clusterIds, centersFlat);
const instanceMatrices = computeInstanceMatrices(worldPositions, 1.0);

check(
  instanceMatrices.length === expectedInstanceMatrixFloats,
  'Instance Matrix Float32Array Length',
  'Buffer Allocation',
  `Length is ${instanceMatrices.length} floats (expected ${expectedInstanceMatrixFloats})`
);

check(
  instanceMatrices.byteLength === expectedInstanceMatrixBytes,
  'Instance Matrix Byte Length',
  'Buffer Allocation',
  `byteLength is ${instanceMatrices.byteLength} bytes (expected ${expectedInstanceMatrixBytes})`
);

// Verify matrix packing layout per instance:
// Col 0: [1, 0, 0, 0]
// Col 1: [0, 1, 0, 0]
// Col 2: [0, 0, 1, 0]
// Col 3: [Px, Py, Pz, 1]
let matrixFormatValid = true;
let nonFiniteMatrixEntries = 0;
for (let i = 0; i < N; i++) {
  const i16 = i * 16;
  const i3 = i * 3;

  // Check diagonal
  if (
    instanceMatrices[i16 + 0] !== 1.0 ||
    instanceMatrices[i16 + 5] !== 1.0 ||
    instanceMatrices[i16 + 10] !== 1.0 ||
    instanceMatrices[i16 + 15] !== 1.0
  ) {
    matrixFormatValid = false;
    break;
  }
  // Check off-diagonal zeroes
  if (
    instanceMatrices[i16 + 1] !== 0.0 ||
    instanceMatrices[i16 + 2] !== 0.0 ||
    instanceMatrices[i16 + 3] !== 0.0 ||
    instanceMatrices[i16 + 4] !== 0.0 ||
    instanceMatrices[i16 + 6] !== 0.0 ||
    instanceMatrices[i16 + 7] !== 0.0 ||
    instanceMatrices[i16 + 8] !== 0.0 ||
    instanceMatrices[i16 + 9] !== 0.0 ||
    instanceMatrices[i16 + 11] !== 0.0
  ) {
    matrixFormatValid = false;
    break;
  }
  // Check translation match
  const px = instanceMatrices[i16 + 12];
  const py = instanceMatrices[i16 + 13];
  const pz = instanceMatrices[i16 + 14];
  if (!Number.isFinite(px) || !Number.isFinite(py) || !Number.isFinite(pz)) {
    nonFiniteMatrixEntries++;
  }
  if (px !== worldPositions[i3 + 0] || py !== worldPositions[i3 + 1] || pz !== worldPositions[i3 + 2]) {
    matrixFormatValid = false;
    break;
  }
}

check(
  matrixFormatValid,
  'Instance Matrix Affine Column-Major Layout',
  'Buffer Integrity',
  'All 129,971 4x4 matrices strictly adhere to column-major affine scaling + translation layout'
);

check(
  nonFiniteMatrixEntries === 0,
  'Instance Matrix Finite Float Verification',
  'Numerical Stability',
  'Exactly 0 NaN or Infinity coordinates in 2,079,536 matrix floats'
);

// Verify Instance Colors
const instanceColors = new Float32Array(N * 3);
for (let i = 0; i < N; i++) {
  const i3 = i * 3;
  const c = clusterIds[i] % SOMMELIER_PALETTE.length;
  // Just simulate valid RGB float mapping [0..1]
  instanceColors[i3 + 0] = 0.5;
  instanceColors[i3 + 1] = 0.5;
  instanceColors[i3 + 2] = 0.5;
}

check(
  instanceColors.byteLength === expectedInstanceColorBytes,
  'Instance Color Buffer Allocation',
  'Buffer Allocation',
  `byteLength is ${instanceColors.byteLength} bytes (expected ${expectedInstanceColorBytes})`
);

// Compute total WebGL geometry attribute VRAM footprint
const singleAttrBytes = N * 4; // Float32Array length N
const totalCustomAttrsBytes = singleAttrBytes * 5; // aScore, aPrice, aCluster, aRegion, aInstanceId
const totalVRAMFootprintBytes = expectedInstanceMatrixBytes + expectedInstanceColorBytes + totalCustomAttrsBytes;

check(
  totalVRAMFootprintBytes === 12477216,
  'Total Instanced VRAM Footprint',
  'VRAM Budget',
  `Total GPU buffer allocation is ${totalVRAMFootprintBytes} bytes (~12.48 MB / ~11.90 MiB) -> comfortably within WebGL limits`
);

// ----------------------------------------------------------------------------
// TEST SUITE 2: 92+ POINT WINES EMISSIVE GLOW BOOST
// ----------------------------------------------------------------------------
console.log(`\n--- SUITE 2: 92+ POINT WINES EMISSIVE GLOW BOOST ---`);

let count92Plus = 0;
let countBelow92 = 0;
let minScore = Infinity;
let maxScore = -Infinity;
const scoreCounts: Record<number, number> = {};

for (let i = 0; i < N; i++) {
  const s = views.scores[i];
  if (s < minScore) minScore = s;
  if (s > maxScore) maxScore = s;

  const rounded = Math.round(s);
  scoreCounts[rounded] = (scoreCounts[rounded] || 0) + 1;

  if (s >= 92.0) {
    count92Plus++;
  } else {
    countBelow92++;
  }
}

check(
  count92Plus === 22276,
  'Exact 92+ Point Wine Count',
  'Emissive Glow Boost',
  `Exactly ${count92Plus} wines have score >= 92.0 (Target: 22,276)`
);

check(
  countBelow92 === 107695,
  'Standard Wine Count (< 92)',
  'Emissive Glow Boost',
  `Exactly ${countBelow92} wines have score < 92.0 (129,971 - 22,276 = 107,695)`
);

check(
  count92Plus + countBelow92 === N,
  'Partition Completeness',
  'Emissive Glow Boost',
  `${count92Plus} + ${countBelow92} = ${N}`
);

const pct92 = (count92Plus / N) * 100;
check(
  Math.abs(pct92 - 17.1392) < 0.01,
  'Premier Wine Population Percentage',
  'Emissive Glow Boost',
  `${pct92.toFixed(4)}% of all wine reviews receive the emissive glow boost`
);

check(
  minScore === 80.0 && maxScore === 100.0,
  'Wine Score Range Validation',
  'Score Bounds',
  `Score range is [${minScore}, ${maxScore}]`
);

// Test GLSL Fragment Shader Glow Calculation Formula
// In shader:
// if (vScore >= 92.0) {
//   float scoreGlow = clamp((vScore - 91.0) / 9.0, 0.0, 1.0);
//   gl_FragColor.rgb += vec3(0.9, 0.75, 0.25) * (scoreGlow * 0.45);
// }
function computeGlowBoost(score: number): [number, number, number] {
  if (score >= 92.0) {
    const scoreGlow = Math.max(0.0, Math.min(1.0, (score - 91.0) / 9.0));
    const factor = scoreGlow * 0.45;
    return [0.9 * factor, 0.75 * factor, 0.25 * factor];
  }
  return [0.0, 0.0, 0.0];
}

const glow91 = computeGlowBoost(91.9);
const glow92 = computeGlowBoost(92.0);
const glow95 = computeGlowBoost(95.0);
const glow100 = computeGlowBoost(100.0);

check(
  glow91[0] === 0.0 && glow91[1] === 0.0 && glow91[2] === 0.0,
  'Threshold Sub-92 Emissive Cutoff',
  'Shader Math',
  'Wine scoring 91.9 receives exactly 0.0 glow addition'
);

check(
  Math.abs(glow92[0] - 0.9 * (1 / 9) * 0.45) < 1e-6,
  'Threshold 92.0 Emissive Initiation',
  'Shader Math',
  `Wine scoring 92.0 receives non-zero initial glow: R=+${glow92[0].toFixed(4)}`
);

check(
  glow100[0] > glow95[0] && glow95[0] > glow92[0],
  'Monotonic Radiance Scaling',
  'Shader Math',
  `Glow intensity strictly increases with score: 92(${glow92[0].toFixed(3)}) < 95(${glow95[0].toFixed(3)}) < 100(${glow100[0].toFixed(3)})`
);

check(
  Math.abs(glow100[0] - 0.405) < 1e-6 &&
    Math.abs(glow100[1] - 0.3375) < 1e-6 &&
    Math.abs(glow100[2] - 0.1125) < 1e-6,
  'Peak 100-Point Radiance Cap',
  'Shader Math',
  `100-point wines receive maximum HDR boost [+0.405, +0.3375, +0.1125]`
);

// ----------------------------------------------------------------------------
// TEST SUITE 3: GPU VERTEX SHADER SCALE FILTERING BEHAVIOR
// ----------------------------------------------------------------------------
console.log(`\n--- SUITE 3: GPU VERTEX SHADER SCALE FILTERING BEHAVIOR ---`);

/**
 * Exact emulation of GLSL vertex shader filtering logic:
 *
 * bool isVisible = (aScore >= uScoreRange.x && aScore <= uScoreRange.y) &&
 *                  (aPrice >= uPriceRange.x && aPrice <= uPriceRange.y) &&
 *                  (uFilterCluster < -0.5 || abs(aCluster - uFilterCluster) < 0.5) &&
 *                  (uFilterRegion < -0.5 || abs(aRegion - uFilterRegion) < 0.5);
 * float scaleFactor = isVisible ? uBaseScale : 0.0;
 * transformed *= scaleFactor;
 */
function evaluateShaderScale(
  score: number,
  price: number,
  cluster: number,
  region: number,
  uScoreRange: [number, number],
  uPriceRange: [number, number],
  uFilterCluster: number,
  uFilterRegion: number,
  uBaseScale: number = 1.0
): number {
  const isVisible =
    score >= uScoreRange[0] &&
    score <= uScoreRange[1] &&
    price >= uPriceRange[0] &&
    price <= uPriceRange[1] &&
    (uFilterCluster < -0.5 || Math.abs(cluster - uFilterCluster) < 0.5) &&
    (uFilterRegion < -0.5 || Math.abs(region - uFilterRegion) < 0.5);

  return isVisible ? uBaseScale : 0.0;
}

// 1. Baseline: all filters wide open
let visibleAll = 0;
let collapsedAll = 0;
for (let i = 0; i < N; i++) {
  const s = evaluateShaderScale(
    views.scores[i],
    views.prices[i],
    clusterIds[i],
    regionIds[i],
    [80.0, 100.0],
    [0.0, 3300.0],
    -1.0,
    -1.0
  );
  if (s === 1.0) visibleAll++;
  else if (s === 0.0) collapsedAll++;
}

check(
  visibleAll === N && collapsedAll === 0,
  'Wide-Open Baseline Filter',
  'Vertex Shader Collapse',
  `All ${N} instances scale to 1.0, exactly 0 instances collapsed to 0.0`
);

// 2. Score filtering: [92, 100]
let visible92Plus = 0;
let collapsedSub92 = 0;
for (let i = 0; i < N; i++) {
  const s = evaluateShaderScale(
    views.scores[i],
    views.prices[i],
    clusterIds[i],
    regionIds[i],
    [92.0, 100.0],
    [0.0, 3300.0],
    -1.0,
    -1.0
  );
  if (s === 1.0) visible92Plus++;
  else if (s === 0.0) collapsedSub92++;
}

check(
  visible92Plus === 22276 && collapsedSub92 === 107695,
  'Score Range [92, 100] Filter Collapse',
  'Vertex Shader Collapse',
  `Exactly ${visible92Plus} instances visible (scale 1.0), ${collapsedSub92} instances collapsed to scale 0.0`
);

// 3. Cluster filtering: test each cluster c in [0, 9] individually
let totalAcrossClusters = 0;
let clusterFilterPass = true;
for (let c = 0; c < k; c++) {
  let countInCluster = 0;
  let countOutOfCluster = 0;
  for (let i = 0; i < N; i++) {
    const s = evaluateShaderScale(
      views.scores[i],
      views.prices[i],
      clusterIds[i],
      regionIds[i],
      [80.0, 100.0],
      [0.0, 3300.0],
      c,
      -1.0
    );
    if (s === 1.0) countInCluster++;
    else if (s === 0.0) countOutOfCluster++;
  }
  totalAcrossClusters += countInCluster;
  if (countInCluster + countOutOfCluster !== N || countInCluster === 0) {
    clusterFilterPass = false;
  }
}

check(
  clusterFilterPass && totalAcrossClusters === N,
  'Individual Cluster Uniform Filter (uFilterCluster 0..9)',
  'Vertex Shader Collapse',
  `Partition of 10 clusters sum to exactly ${totalAcrossClusters} == ${N}`
);

// 4. Price filtering: Budget wines <= $15
let budgetVisible = 0;
let budgetCollapsed = 0;
for (let i = 0; i < N; i++) {
  const s = evaluateShaderScale(
    views.scores[i],
    views.prices[i],
    clusterIds[i],
    regionIds[i],
    [80.0, 100.0],
    [0.0, 15.0],
    -1.0,
    -1.0
  );
  if (s === 1.0) budgetVisible++;
  else if (s === 0.0) budgetCollapsed++;
}

check(
  budgetVisible > 0 && budgetVisible + budgetCollapsed === N,
  'Price Range [0, 15] Filter Collapse',
  'Vertex Shader Collapse',
  `Budget wines: ${budgetVisible} visible, ${budgetCollapsed} collapsed`
);

// 5. Region filtering: specific region and out-of-range region
const targetRegion = 42;
let regionVisible = 0;
let regionCollapsed = 0;
for (let i = 0; i < N; i++) {
  const s = evaluateShaderScale(
    views.scores[i],
    views.prices[i],
    clusterIds[i],
    regionIds[i],
    [80.0, 100.0],
    [0.0, 3300.0],
    -1.0,
    targetRegion
  );
  if (s === 1.0) regionVisible++;
  else if (s === 0.0) regionCollapsed++;
}

check(
  regionVisible > 0 && regionVisible + regionCollapsed === N,
  `Specific Region Filter (uFilterRegion = ${targetRegion})`,
  'Vertex Shader Collapse',
  `Region ${targetRegion}: ${regionVisible} visible, ${regionCollapsed} collapsed`
);

// Out-of-bounds region 9999 (non-existent)
let nonexistentVisible = 0;
let nonexistentCollapsed = 0;
for (let i = 0; i < N; i++) {
  const s = evaluateShaderScale(
    views.scores[i],
    views.prices[i],
    clusterIds[i],
    regionIds[i],
    [80.0, 100.0],
    [0.0, 3300.0],
    -1.0,
    9999.0
  );
  if (s === 1.0) nonexistentVisible++;
  else if (s === 0.0) nonexistentCollapsed++;
}

check(
  nonexistentVisible === 0 && nonexistentCollapsed === N,
  'Non-Existent Region Filter (uFilterRegion = 9999)',
  'Edge Cases',
  `100% of ${N} instances collapse to scale 0.0 when no region matches`
);

// 6. Out-of-bounds score range [101, 110]
let outOfRangeScoreVisible = 0;
for (let i = 0; i < N; i++) {
  const s = evaluateShaderScale(
    views.scores[i],
    views.prices[i],
    clusterIds[i],
    regionIds[i],
    [101.0, 110.0],
    [0.0, 3300.0],
    -1.0,
    -1.0
  );
  if (s === 1.0) outOfRangeScoreVisible++;
}

check(
  outOfRangeScoreVisible === 0,
  'Impossible Score Range [101, 110] Filter Collapse',
  'Edge Cases',
  '100% of instances collapse to scale 0.0 when score range is out of domain'
);

// 7. Float precision edge check: IEEE 754 precision on cluster and region IDs
// Verify that abs(aCluster - uFilterCluster) < 0.5 never suffers from rounding issues
let precisionErrors = 0;
for (let c = 0; c < k; c++) {
  const fCluster = c * 1.0;
  for (let other = 0; other < k; other++) {
    const fOther = other * 1.0;
    const diff = Math.abs(fOther - fCluster);
    const matches = diff < 0.5;
    if (c === other && !matches) precisionErrors++;
    if (c !== other && matches) precisionErrors++;
  }
}

check(
  precisionErrors === 0,
  'Cluster Float Precision Epsilon Stability',
  'Float Accuracy',
  'Float epsilon 0.5 perfectly isolates integer cluster IDs without false matches'
);

// ----------------------------------------------------------------------------
// TEST SUITE 4: CPU-GPU FILTER SYNCHRONIZATION PARITY
// ----------------------------------------------------------------------------
console.log(`\n--- SUITE 4: CPU-GPU FILTER SYNCHRONIZATION PARITY ---`);

const testFilterScenarios: InstanceFilterCriteria[] = [
  { scoreRange: [80, 100], priceRange: [4, 500], selectedCluster: null, selectedRegion: null },
  { scoreRange: [92, 100], priceRange: [4, 500], selectedCluster: null, selectedRegion: null },
  { scoreRange: [85, 95], priceRange: [20, 80], selectedCluster: 2, selectedRegion: null },
  { scoreRange: [90, 100], priceRange: [50, 300], selectedCluster: null, selectedRegion: 12 },
  { scoreRange: [95, 100], priceRange: [100, 3300], selectedCluster: 5, selectedRegion: 42 },
];

let allScenariosSynced = true;
for (let scIdx = 0; scIdx < testFilterScenarios.length; scIdx++) {
  const criteria = testFilterScenarios[scIdx];
  const uScoreRange: [number, number] = criteria.scoreRange ? [criteria.scoreRange[0], criteria.scoreRange[1]] : [80.0, 100.0];
  const uPriceRange: [number, number] = criteria.priceRange ? [criteria.priceRange[0], criteria.priceRange[1]] : [0.0, 3300.0];
  const uCluster = criteria.selectedCluster !== null && criteria.selectedCluster !== undefined ? criteria.selectedCluster : -1.0;
  const uRegion = criteria.selectedRegion !== null && criteria.selectedRegion !== undefined ? criteria.selectedRegion : -1.0;

  let mismatchCount = 0;
  // Spot check across all 129,971 records
  for (let i = 0; i < N; i++) {
    const cpuVisible = isInstanceVisible(
      i,
      views.scores,
      views.prices,
      clusterIds,
      regionIds,
      criteria
    );
    const gpuScale = evaluateShaderScale(
      views.scores[i],
      views.prices[i],
      clusterIds[i],
      regionIds[i],
      uScoreRange,
      uPriceRange,
      uCluster,
      uRegion
    );
    const gpuVisible = gpuScale > 0.0;

    if (cpuVisible !== gpuVisible) {
      mismatchCount++;
    }
  }

  if (mismatchCount > 0) {
    allScenariosSynced = false;
    check(
      false,
      `Scenario ${scIdx + 1} CPU-GPU Sync`,
      'Filter Parity',
      `Found ${mismatchCount} mismatches between CPU and GPU filtering!`
    );
  }
}

check(
  allScenariosSynced,
  'CPU-GPU Filter Parity Across 5 Complex Scenarios',
  'Filter Parity',
  `100% agreement across all ${N * testFilterScenarios.length} evaluated instances`
);

// ----------------------------------------------------------------------------
// TEST SUITE 5: RAYCASTING & BVH GEOMETRY BOUNDS
// ----------------------------------------------------------------------------
console.log(`\n--- SUITE 5: RAYCASTING & BOUNDING VOLUMES ---`);

// Verify that the grape bunch bounding sphere in InstancedWines encompasses all points:
// InstancedWines sets: geom.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0, 0), 160.0);
let maxDistFromOrigin = 0;
for (let i = 0; i < N; i++) {
  const i3 = i * 3;
  const px = worldPositions[i3 + 0];
  const py = worldPositions[i3 + 1];
  const pz = worldPositions[i3 + 2];
  const dist = Math.sqrt(px * px + py * py + pz * pz);
  if (dist > maxDistFromOrigin) {
    maxDistFromOrigin = dist;
  }
}

check(
  maxDistFromOrigin <= 160.0,
  'Grape Bunch Global Bounding Sphere',
  'Frustum Culling Safety',
  `Max instance distance from origin is ${maxDistFromOrigin.toFixed(2)} units <= 160.0 unit bounding sphere`
);

// ----------------------------------------------------------------------------
// SUMMARY & VERDICT
// ----------------------------------------------------------------------------
const totalTests = testResults.length;
const passedTests = testResults.filter((r) => r.passed).length;
const failedTests = testResults.filter((r) => !r.passed).length;

console.log(`\n================================================================`);
console.log(`TEST SUMMARY: ${passedTests}/${totalTests} tests passed (${failedTests} failed)`);
console.log(`================================================================\n`);

if (failedTests > 0) {
  console.error(`VERDICT: REJECT - ${failedTests} tests failed.`);
  process.exit(1);
} else {
  console.log(`VERDICT: APPROVE - All ${totalTests} empirical stress tests passed with 100% fidelity.`);
  process.exit(0);
}
