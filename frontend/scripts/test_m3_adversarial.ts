/**
 * frontend/scripts/test_m3_adversarial.ts
 *
 * EMPIRICAL ADVERSARIAL TEST HARNESS FOR MILESTONE 3
 * Tests:
 * 1. Binary buffer unpacking & validation against authoritative 129,971 records in wine_data.bin
 * 2. Conical layout mathematics, coordinate bounds, numerical stability (NaN/Inf)
 * 3. Array shapes, byte alignments, neighbor graph topology (no self-loops, no duplicates)
 * 4. Micro UMAP coordinates unit sphere bounds (||r|| <= 1.0)
 * 5. Bounding spheres and instance matrix packing
 * 6. Adversarial attack inputs (corrupted magic, truncated buffer, bad offsets, invalid k)
 * 7. Performance benchmarks
 */

import * as fs from 'node:fs';
import * as path from 'node:path';
import {
  MAGIC_NUMBER,
  SCHEMA_VERSION,
  HEADER_SIZE,
  BYTES_PER_RECORD,
  parseBinaryHeader,
  createDatasetViews,
  computeDatasetStats,
  type WineDataArrays,
} from '../src/types/wine.ts';

import {
  computeClusterCenters,
  computeClusterCentersFlat,
  computeWorldPositions,
  computeInstanceMatrices,
  getClusterBoundingSpheres,
  getNodeWorldPosition,
  isInstanceVisible,
} from '../src/math/conicalLayout.ts';

interface TestResult {
  suite: string;
  test: string;
  passed: boolean;
  details?: string;
  error?: string;
}

const results: TestResult[] = [];

function assert(condition: boolean, test: string, suite: string, details?: string) {
  if (condition) {
    results.push({ suite, test, passed: true, details });
  } else {
    results.push({ suite, test, passed: false, details: details || 'Assertion failed' });
    console.error(`[FAIL] [${suite}] ${test}: ${details || 'Assertion failed'}`);
  }
}

function assertThrows(fn: () => void, test: string, suite: string, expectedMsgSubstr?: string) {
  try {
    fn();
    results.push({ suite, test, passed: false, details: 'Expected function to throw, but it succeeded' });
    console.error(`[FAIL] [${suite}] ${test}: Expected throw, but succeeded`);
  } catch (err: any) {
    const msg = err?.message || String(err);
    if (!expectedMsgSubstr || msg.includes(expectedMsgSubstr)) {
      results.push({ suite, test, passed: true, details: `Threw as expected: "${msg}"` });
    } else {
      results.push({ suite, test, passed: false, details: `Threw "${msg}", expected substring "${expectedMsgSubstr}"` });
      console.error(`[FAIL] [${suite}] ${test}: Threw "${msg}", expected substring "${expectedMsgSubstr}"`);
    }
  }
}

async function runAdversarialSuite() {
  console.log('='.repeat(80));
  console.log('STARTING EMPIRICAL ADVERSARIAL TEST SUITE FOR MILESTONE 3');
  console.log('='.repeat(80));

  const binPath = path.resolve('public/wine_data.bin');
  if (!fs.existsSync(binPath)) {
    throw new Error(`wine_data.bin not found at ${binPath}`);
  }

  const rawBuffer = fs.readFileSync(binPath);
  const arrayBuffer = rawBuffer.buffer.slice(
    rawBuffer.byteOffset,
    rawBuffer.byteOffset + rawBuffer.byteLength
  );

  console.log(`Loaded wine_data.bin: ${arrayBuffer.byteLength} bytes`);

  // =========================================================================
  // SUITE 1: Binary Header & Offset Contract Verification
  // =========================================================================
  const s1 = 'Suite 1: Binary Header & Contract';
  
  assert(
    arrayBuffer.byteLength === HEADER_SIZE + BYTES_PER_RECORD * 129971,
    'Total file size matches exact 64 + 44*N bytes',
    s1,
    `Size: ${arrayBuffer.byteLength} bytes (expected 5,718,788)`
  );

  const t0Header = performance.now();
  const header = parseBinaryHeader(arrayBuffer);
  const headerParseTime = performance.now() - t0Header;

  assert(header.magic === MAGIC_NUMBER, 'Header magic is 0x454E4957 (WINE)', s1);
  assert(header.version === SCHEMA_VERSION, 'Header version is 1', s1);
  assert(header.recordCount === 129971, 'Header record count is exactly 129,971', s1);
  assert(header.clusterCount === 10, 'Header cluster count is 10', s1);
  assert(header.kNeighbors === 5, 'Header kNeighbors is 5', s1);
  assert(header.flags === 0, 'Header flags is 0', s1);

  // Exact byte offsets checks
  const N = 129971;
  assert(header.offsetPositions === 64, 'Offset positions is 64', s1);
  assert(header.offsetScores === 64 + 12 * N, `Offset scores is 64 + 12*N (${64 + 12 * N})`, s1);
  assert(header.offsetPrices === 64 + 16 * N, `Offset prices is 64 + 16*N (${64 + 16 * N})`, s1);
  assert(header.offsetClusters === 64 + 20 * N, `Offset clusters is 64 + 20*N (${64 + 20 * N})`, s1);
  assert(header.offsetRegions === 64 + 22 * N, `Offset regions is 64 + 22*N (${64 + 22 * N})`, s1);
  assert(header.offsetNeighbors === 64 + 24 * N, `Offset neighbors is 64 + 24*N (${64 + 24 * N})`, s1);

  // 4-byte / 2-byte alignment
  assert(header.offsetPositions % 4 === 0, 'offsetPositions is 4-byte aligned', s1);
  assert(header.offsetScores % 4 === 0, 'offsetScores is 4-byte aligned', s1);
  assert(header.offsetPrices % 4 === 0, 'offsetPrices is 4-byte aligned', s1);
  assert(header.offsetClusters % 2 === 0, 'offsetClusters is 2-byte aligned', s1);
  assert(header.offsetRegions % 2 === 0, 'offsetRegions is 2-byte aligned', s1);
  assert(header.offsetNeighbors % 4 === 0, 'offsetNeighbors is 4-byte aligned', s1);

  // =========================================================================
  // SUITE 2: TypedArray Views & Data Invariants
  // =========================================================================
  const s2 = 'Suite 2: TypedArray Views & Invariants';
  
  const t0Views = performance.now();
  const views: WineDataArrays = createDatasetViews(arrayBuffer, header);
  const viewsParseTime = performance.now() - t0Views;

  assert(views.positions.length === 3 * N, `positions shape is exactly (3*N) = ${3 * N}`, s2);
  assert(views.scores.length === N, `scores shape is exactly N = ${N}`, s2);
  assert(views.prices.length === N, `prices shape is exactly N = ${N}`, s2);
  assert(views.clusters.length === N, `clusters shape is exactly N = ${N}`, s2);
  assert(views.regions.length === N, `regions shape is exactly N = ${N}`, s2);
  assert(views.neighbors.length === 5 * N, `neighbors shape is exactly (5*N) = ${5 * N}`, s2);

  // Deep scan across all 129,971 records:
  let nanCount = 0;
  let infCount = 0;
  let minScore = Infinity;
  let maxScore = -Infinity;
  let minPrice = Infinity;
  let maxPrice = -Infinity;
  let invalidClusterCount = 0;
  let maxSphereRadius = 0;
  let selfLoopCount = 0;
  let duplicateNeighborCount = 0;
  let invalidNeighborIndexCount = 0;

  for (let i = 0; i < N; i++) {
    // Check positions
    const i3 = i * 3;
    const px = views.positions[i3 + 0];
    const py = views.positions[i3 + 1];
    const pz = views.positions[i3 + 2];
    if (Number.isNaN(px) || Number.isNaN(py) || Number.isNaN(pz)) nanCount++;
    if (!Number.isFinite(px) || !Number.isFinite(py) || !Number.isFinite(pz)) infCount++;

    const r = Math.sqrt(px * px + py * py + pz * pz);
    if (r > maxSphereRadius) maxSphereRadius = r;

    // Check score
    const sc = views.scores[i];
    if (Number.isNaN(sc)) nanCount++;
    if (!Number.isFinite(sc)) infCount++;
    if (sc < minScore) minScore = sc;
    if (sc > maxScore) maxScore = sc;

    // Check price
    const pr = views.prices[i];
    if (Number.isNaN(pr)) nanCount++;
    if (!Number.isFinite(pr)) infCount++;
    if (pr < minPrice) minPrice = pr;
    if (pr > maxPrice) maxPrice = pr;

    // Check cluster
    const cl = views.clusters[i];
    if (cl < 0 || cl >= header.clusterCount) invalidClusterCount++;

    // Check neighbors (5 per record)
    const i5 = i * 5;
    const nbSet = new Set<number>();
    for (let j = 0; j < 5; j++) {
      const nb = views.neighbors[i5 + j];
      if (nb < 0 || nb >= N) invalidNeighborIndexCount++;
      if (nb === i) selfLoopCount++;
      if (nbSet.has(nb)) duplicateNeighborCount++;
      nbSet.add(nb);
    }
  }

  assert(nanCount === 0, 'Zero NaN values across all 129,971 records', s2, `Found ${nanCount} NaNs`);
  assert(infCount === 0, 'Zero Inf values across all 129,971 records', s2, `Found ${infCount} Infs`);
  assert(minScore >= 80 && maxScore <= 100, `Scores bounded in [80, 100] (min: ${minScore}, max: ${maxScore})`, s2);
  assert(minPrice >= 4.0 && Number.isFinite(maxPrice), `Prices valid (min: $${minPrice}, max: $${maxPrice})`, s2);
  assert(invalidClusterCount === 0, `All cluster IDs in [0, ${header.clusterCount - 1}]`, s2, `Invalid: ${invalidClusterCount}`);
  assert(
    maxSphereRadius <= 1.00001,
    `UMAP coordinates strictly inside unit sphere ||r|| <= 1.0 (max ||r||: ${maxSphereRadius.toFixed(6)})`,
    s2
  );
  assert(invalidNeighborIndexCount === 0, 'All neighbor indices within [0, N - 1]', s2, `Invalid: ${invalidNeighborIndexCount}`);
  assert(selfLoopCount === 0, 'Zero self-loops in sensory twin graph (no wine is its own twin)', s2, `Self loops: ${selfLoopCount}`);
  assert(duplicateNeighborCount === 0, 'Zero duplicate twins per wine (all 5 neighbors are distinct)', s2, `Duplicates: ${duplicateNeighborCount}`);

  // Dataset summary statistics helper
  const stats = computeDatasetStats(views.scores, views.prices, header.clusterCount, 1614);
  assert(stats.totalWines === N, 'DatasetStats reports correct totalWines', s2);
  assert(stats.minScore === minScore && stats.maxScore === maxScore, 'DatasetStats reports exact score bounds', s2);
  assert(stats.minPrice === minPrice && stats.maxPrice === maxPrice, 'DatasetStats reports exact price bounds', s2);

  // =========================================================================
  // SUITE 3: Conical Layout Mathematics
  // =========================================================================
  const s3 = 'Suite 3: Conical Layout Mathematics';

  const centers = computeClusterCenters(header.clusterCount);
  assert(centers.length === header.clusterCount, `Cluster centers count equals ${header.clusterCount}`, s3);

  // Check spiral properties
  let centersNanCount = 0;
  let centersInfCount = 0;
  let minClusterY = Infinity;
  let maxClusterY = -Infinity;
  let minConeRadius = Infinity;
  let maxConeRadius = -Infinity;
  let isYMonotonic = true;
  let isRadiusMonotonic = true;

  for (let c = 0; c < centers.length; c++) {
    const ctr = centers[c];
    if (Number.isNaN(ctr.x) || Number.isNaN(ctr.y) || Number.isNaN(ctr.z)) centersNanCount++;
    if (!Number.isFinite(ctr.x) || !Number.isFinite(ctr.y) || !Number.isFinite(ctr.z)) centersInfCount++;

    if (ctr.y < minClusterY) minClusterY = ctr.y;
    if (ctr.y > maxClusterY) maxClusterY = ctr.y;
    if (ctr.coneRadius < minConeRadius) minConeRadius = ctr.coneRadius;
    if (ctr.coneRadius > maxConeRadius) maxConeRadius = ctr.coneRadius;

    // Check cylinder radius match: sqrt(x^2 + z^2) == coneRadius
    const radialDist = Math.sqrt(ctr.x * ctr.x + ctr.z * ctr.z);
    const radiusError = Math.abs(radialDist - ctr.coneRadius);
    assert(radiusError < 1e-4, `Cluster ${c} radial position matches coneRadius (err: ${radiusError.toExponential(2)})`, s3);

    if (c > 0) {
      if (ctr.y <= centers[c - 1].y) isYMonotonic = false;
      if (ctr.coneRadius <= centers[c - 1].coneRadius) isRadiusMonotonic = false;
    }
  }

  assert(centersNanCount === 0, 'Zero NaNs in cluster centers', s3);
  assert(centersInfCount === 0, 'Zero Infs in cluster centers', s3);
  assert(isYMonotonic, 'Cluster center Y positions are strictly monotonic ascending along cone', s3);
  assert(isRadiusMonotonic, 'Cluster cone radii are strictly monotonic ascending (inverted cone shape)', s3);

  // Specific bounds for H=200, R_bottom=12, R_top=85, k=10
  // t_0 = 0.5/10 = 0.05 => Y_0 = -100 + 0.05*200 = -90.0
  // t_9 = 9.5/10 = 0.95 => Y_9 = -100 + 0.95*200 = +90.0
  assert(Math.abs(minClusterY - (-90.0)) < 1e-4, `minClusterY is -90.0 (actual: ${minClusterY})`, s3);
  assert(Math.abs(maxClusterY - 90.0) < 1e-4, `maxClusterY is +90.0 (actual: ${maxClusterY})`, s3);
  assert(minConeRadius >= 12.0 && maxConeRadius <= 85.0, `Cone radii strictly bounded in [12, 85] (min: ${minConeRadius.toFixed(2)}, max: ${maxConeRadius.toFixed(2)})`, s3);

  // Test computeClusterCentersFlat
  const flatCenters = computeClusterCentersFlat(header.clusterCount);
  assert(flatCenters.length === header.clusterCount * 3, `Flat centers length is ${header.clusterCount * 3}`, s3);
  let flatMatch = true;
  for (let c = 0; c < header.clusterCount; c++) {
    const c3 = c * 3;
    if (
      Math.abs(flatCenters[c3 + 0] - centers[c].x) > 1e-5 ||
      Math.abs(flatCenters[c3 + 1] - centers[c].y) > 1e-5 ||
      Math.abs(flatCenters[c3 + 2] - centers[c].z) > 1e-5
    ) {
      flatMatch = false;
    }
  }
  assert(flatMatch, 'computeClusterCentersFlat exactly matches computeClusterCenters', s3);

  // =========================================================================
  // SUITE 4: Vectorized World Positions & Bounding Geometry
  // =========================================================================
  const s4 = 'Suite 4: World Positions & Bounding Geometry';

  const t0World = performance.now();
  const worldPositions = computeWorldPositions(views.positions, views.clusters, flatCenters, 24.0);
  const worldPositionsTime = performance.now() - t0World;

  assert(worldPositions.length === 3 * N, `worldPositions length is 3*N = ${3 * N}`, s4);

  let worldNan = 0;
  let worldInf = 0;
  let maxClusterDist = 0;
  let minWx = Infinity, maxWx = -Infinity;
  let minWy = Infinity, maxWy = -Infinity;
  let minWz = Infinity, maxWz = -Infinity;

  for (let i = 0; i < N; i++) {
    const i3 = i * 3;
    const wx = worldPositions[i3 + 0];
    const wy = worldPositions[i3 + 1];
    const wz = worldPositions[i3 + 2];

    if (Number.isNaN(wx) || Number.isNaN(wy) || Number.isNaN(wz)) worldNan++;
    if (!Number.isFinite(wx) || !Number.isFinite(wy) || !Number.isFinite(wz)) worldInf++;

    if (wx < minWx) minWx = wx;
    if (wx > maxWx) maxWx = wx;
    if (wy < minWy) minWy = wy;
    if (wy > maxWy) maxWy = wy;
    if (wz < minWz) minWz = wz;
    if (wz > maxWz) maxWz = wz;

    const clusterId = views.clusters[i];
    const cx = flatCenters[clusterId * 3 + 0];
    const cy = flatCenters[clusterId * 3 + 1];
    const cz = flatCenters[clusterId * 3 + 2];

    const dx = wx - cx;
    const dy = wy - cy;
    const dz = wz - cz;
    const dist = Math.sqrt(dx * dx + dy * dy + dz * dz);
    if (dist > maxClusterDist) maxClusterDist = dist;
  }

  assert(worldNan === 0, 'Zero NaNs in all 129,971 world positions', s4);
  assert(worldInf === 0, 'Zero Infs in all 129,971 world positions', s4);
  assert(
    maxClusterDist <= 24.0001,
    `All nodes strictly within 24.0 units of cluster center (max distance: ${maxClusterDist.toFixed(4)})`,
    s4
  );

  console.log(`World bounds: X=[${minWx.toFixed(2)}, ${maxWx.toFixed(2)}], Y=[${minWy.toFixed(2)}, ${maxWy.toFixed(2)}], Z=[${minWz.toFixed(2)}, ${maxWz.toFixed(2)}]`);

  // Bounding spheres validation
  const boundingSpheres = getClusterBoundingSpheres(centers, 25.0);
  assert(boundingSpheres.length === header.clusterCount, 'Cluster bounding spheres count equals cluster count', s4);
  let allPointsInSpheres = true;
  for (let i = 0; i < N; i++) {
    const clusterId = views.clusters[i];
    const sphere = boundingSpheres[clusterId];
    const i3 = i * 3;
    const dx = worldPositions[i3 + 0] - sphere.center[0];
    const dy = worldPositions[i3 + 1] - sphere.center[1];
    const dz = worldPositions[i3 + 2] - sphere.center[2];
    const d = Math.sqrt(dx * dx + dy * dy + dz * dz);
    if (d > sphere.radius) {
      allPointsInSpheres = false;
      break;
    }
  }
  assert(allPointsInSpheres, 'All 129,971 nodes are strictly contained in their cluster bounding spheres (R=25.0)', s4);

  // Test getNodeWorldPosition
  const p0 = getNodeWorldPosition(0, worldPositions);
  assert(
    p0[0] === worldPositions[0] && p0[1] === worldPositions[1] && p0[2] === worldPositions[2],
    'getNodeWorldPosition returns exact O(1) coordinates',
    s4
  );

  // =========================================================================
  // SUITE 5: Zero-Allocation Instance Matrices Packing
  // =========================================================================
  const s5 = 'Suite 5: Instance Matrices Packing';

  const t0Matrix = performance.now();
  const matrices = computeInstanceMatrices(worldPositions, 1.0);
  const matrixPackingTime = performance.now() - t0Matrix;

  assert(matrices.length === 16 * N, `matrices length is 16*N = ${16 * N}`, s5);

  // Spot-check first, middle, last matrix for 4x4 column-major affine transform layout
  const spotCheckIndices = [0, Math.floor(N / 2), N - 1];
  let matrixValid = true;

  for (const idx of spotCheckIndices) {
    const base = idx * 16;
    const i3 = idx * 3;

    // Col 0: [1, 0, 0, 0]
    if (matrices[base + 0] !== 1.0 || matrices[base + 1] !== 0.0 || matrices[base + 2] !== 0.0 || matrices[base + 3] !== 0.0) matrixValid = false;
    // Col 1: [0, 1, 0, 0]
    if (matrices[base + 4] !== 0.0 || matrices[base + 5] !== 1.0 || matrices[base + 6] !== 0.0 || matrices[base + 7] !== 0.0) matrixValid = false;
    // Col 2: [0, 0, 1, 0]
    if (matrices[base + 8] !== 0.0 || matrices[base + 9] !== 0.0 || matrices[base + 10] !== 1.0 || matrices[base + 11] !== 0.0) matrixValid = false;
    // Col 3: [Px, Py, Pz, 1]
    if (
      matrices[base + 12] !== worldPositions[i3 + 0] ||
      matrices[base + 13] !== worldPositions[i3 + 1] ||
      matrices[base + 14] !== worldPositions[i3 + 2] ||
      matrices[base + 15] !== 1.0
    ) matrixValid = false;
  }

  assert(matrixValid, 'computeInstanceMatrices packs valid column-major 4x4 affine transform matrices', s5);

  // =========================================================================
  // SUITE 6: UI Filtering Logic Synchronization
  // =========================================================================
  const s6 = 'Suite 6: UI Filtering Invariants';

  // Test full visibility with default criteria
  const vis0 = isInstanceVisible(0, views.scores, views.prices, views.clusters, views.regions, {});
  assert(vis0 === true, 'Empty criteria passes visibility', s6);

  // Test score filter
  const s0 = views.scores[0];
  const visScorePass = isInstanceVisible(0, views.scores, views.prices, views.clusters, views.regions, {
    scoreRange: [s0 - 1, s0 + 1],
  });
  const visScoreFail = isInstanceVisible(0, views.scores, views.prices, views.clusters, views.regions, {
    scoreRange: [s0 + 1, s0 + 2],
  });
  assert(visScorePass === true && visScoreFail === false, 'Score range filter operates correctly', s6);

  // Test cluster filter
  const c0 = views.clusters[0];
  const visClusterPass = isInstanceVisible(0, views.scores, views.prices, views.clusters, views.regions, {
    selectedCluster: c0,
  });
  const visClusterFail = isInstanceVisible(0, views.scores, views.prices, views.clusters, views.regions, {
    selectedCluster: (c0 + 1) % header.clusterCount,
  });
  assert(visClusterPass === true && visClusterFail === false, 'Cluster selector filter operates correctly', s6);

  // =========================================================================
  // SUITE 7: Adversarial Stress Tests & Malformed Inputs
  // =========================================================================
  const s7 = 'Suite 7: Adversarial Attacks & Edge Cases';

  // 1. Buffer smaller than header (63 bytes)
  const tinyBuffer = new ArrayBuffer(63);
  assertThrows(
    () => parseBinaryHeader(tinyBuffer),
    'Buffer smaller than 64-byte header throws descriptive error',
    s7,
    'Buffer size (63 bytes) is too small'
  );

  // 2. Corrupted magic number
  const badMagicBuf = arrayBuffer.slice(0, HEADER_SIZE + BYTES_PER_RECORD * 10);
  new Uint32Array(badMagicBuf)[0] = 0xDEADBEEF;
  assertThrows(
    () => parseBinaryHeader(badMagicBuf),
    'Corrupted magic number throws',
    s7,
    'Invalid binary magic'
  );

  // 3. Unsupported schema version (version = 99)
  const badVerBuf = arrayBuffer.slice(0, HEADER_SIZE + BYTES_PER_RECORD * 10);
  new Uint32Array(badVerBuf)[1] = 99;
  assertThrows(
    () => parseBinaryHeader(badVerBuf),
    'Unsupported schema version throws',
    s7,
    'Unsupported schema version'
  );

  // 4. File size mismatch (buffer has extra trailing byte)
  const badSizeBuf = new ArrayBuffer(HEADER_SIZE + BYTES_PER_RECORD * 10 + 1);
  const u32 = new Uint32Array(badSizeBuf, 0, 16);
  u32[0] = MAGIC_NUMBER;
  u32[1] = SCHEMA_VERSION;
  u32[2] = 10; // 10 records
  assertThrows(
    () => parseBinaryHeader(badSizeBuf),
    'Total byte length mismatch throws',
    s7,
    'Buffer size mismatch'
  );

  // 5. Misaligned offsets (e.g. offsetPositions = 65 instead of 64)
  const misalignedBuf = new ArrayBuffer(HEADER_SIZE + BYTES_PER_RECORD * 10);
  const u32Mis = new Uint32Array(misalignedBuf, 0, 16);
  u32Mis[0] = MAGIC_NUMBER;
  u32Mis[1] = SCHEMA_VERSION;
  u32Mis[2] = 10;
  u32Mis[6] = 65; // unaligned offsetPositions
  assertThrows(
    () => parseBinaryHeader(misalignedBuf),
    'Unaligned offsetPositions throws alignment error',
    s7,
    'not 4-byte aligned'
  );

  // 6. Insufficient localPositions passed to computeWorldPositions
  assertThrows(
    () => computeWorldPositions(new Float32Array(10), views.clusters, flatCenters, 24.0),
    'Insufficient localPositions buffer throws descriptive error',
    s7,
    'insufficient for'
  );

  // 7. Extreme k values in conical layout math
  const k1Centers = computeClusterCenters(1);
  assert(k1Centers.length === 1 && !Number.isNaN(k1Centers[0].x), 'computeClusterCenters handles k=1 gracefully', s7);
  assert(Math.abs(k1Centers[0].y - 0.0) < 1e-4, 'k=1 center is located at Y=0.0', s7);

  const k100Centers = computeClusterCenters(100);
  assert(k100Centers.length === 100, 'computeClusterCenters handles large k=100 gracefully', s7);
  let k100Finite = true;
  for (const c of k100Centers) {
    if (!Number.isFinite(c.x) || !Number.isFinite(c.y) || !Number.isFinite(c.z)) k100Finite = false;
  }
  assert(k100Finite, 'All k=100 centers are finite and valid numbers', s7);

  // =========================================================================
  // BENCHMARKS
  // =========================================================================
  console.log('\n--- PERFORMANCE BENCHMARKS (129,971 Records) ---');
  console.log(`parseBinaryHeader:      ${headerParseTime.toFixed(3)} ms`);
  console.log(`createDatasetViews:     ${viewsParseTime.toFixed(3)} ms`);
  console.log(`computeWorldPositions:  ${worldPositionsTime.toFixed(2)} ms`);
  console.log(`computeInstanceMatrices:${matrixPackingTime.toFixed(2)} ms`);
  console.log('------------------------------------------------\n');

  // Summary
  const passedCount = results.filter((r) => r.passed).length;
  const failedCount = results.filter((r) => !r.passed).length;

  console.log('='.repeat(80));
  console.log(`ADVERSARIAL VERIFICATION COMPLETE: ${passedCount} PASSED, ${failedCount} FAILED (Total: ${results.length})`);
  console.log('='.repeat(80));

  if (failedCount > 0) {
    console.error(`FAILED TESTS (${failedCount}):`);
    for (const r of results.filter((r) => !r.passed)) {
      console.error(` - [${r.suite}] ${r.test}: ${r.details}`);
    }
    process.exit(1);
  } else {
    console.log('ALL EMPIRICAL ASSERTIONS PASSED WITH ZERO ERRORS.');
    process.exit(0);
  }
}

runAdversarialSuite().catch((err) => {
  console.error('Unhandled failure in adversarial test harness:', err);
  process.exit(1);
});
