/**
 * frontend/scripts/test_challenger_m4_adversarial.ts
 *
 * EMPIRICAL ADVERSARIAL STRESS TEST HARNESS FOR MILESTONE 4
 * Author: Challenger M4 1 (teamwork_preview_challenger)
 *
 * Rigorously stress-tests:
 * 1. Extreme & Degenerate Coordinates (origins, poles, Mx=Mz=0, collinear, identical, near-epsilon, huge magnitudes).
 * 2. Invariant Verification across 1,000 random point pairs: CP_radius == M_radius + 18.0000.
 * 3. High-Volume BVH Raycaster Latency Benchmarking (500 random & targeted rays against all 129,971 instances).
 *    Asserts average query latency strictly < 0.1 ms.
 * 4. Filter Boundary Culling: Asserts that score < minScore or price < minPrice instances are NEVER returned as hits.
 */

import * as fs from 'node:fs';
import * as path from 'node:path';
import * as THREE from 'three';
import {
  calculateBezierControlPoint,
  sampleQuadraticBezier,
  writeCurveSegmentsToBuffer,
  writeNeighborSplinesBuffer,
  DEFAULT_ARCH_HEIGHT,
  EPSILON,
} from '../src/math/bezierSpline';
import {
  buildClusterSpatialIndex,
  raycastTwoPhase,
} from '../src/math/bvhRaycast';
import {
  computeClusterCentersFlat,
  computeWorldPositions,
  isInstanceVisible,
} from '../src/math/conicalLayout';
import { parseBinaryHeader, createDatasetViews } from '../src/types/wine';

let testPassCount = 0;
let testFailCount = 0;

function assert(condition: boolean, testName: string, detail: string = '') {
  if (!condition) {
    console.error(`❌ [FAIL] ${testName}${detail ? ': ' + detail : ''}`);
    testFailCount++;
    throw new Error(`Assertion failed: ${testName} - ${detail}`);
  } else {
    console.log(`✅ [PASS] ${testName}${detail ? ' (' + detail + ')' : ''}`);
    testPassCount++;
  }
}

console.log('='.repeat(80));
console.log('CHALLENGER M4-1 ADVERSARIAL STRESS TEST SUITE');
console.log('='.repeat(80));

// ============================================================================
// PART 1: Extreme & Degenerate Coordinates for Bezier Spline
// ============================================================================
console.log('\n--- PART 1: Extreme & Degenerate Coordinates for Bezier Spline ---');

// 1.1 Identical Points
{
  const testCases: [number, number, number][] = [
    [0, 0, 0],          // Origin
    [0, 50, 0],         // On Y axis (pole)
    [35, -20, 45],      // Arbitrary 3D point
    [-80, 0, -80],      // Negative quadrant
  ];

  for (const pt of testCases) {
    const [cpx, cpy, cpz] = calculateBezierControlPoint(pt, pt, 18.0);
    assert(!Number.isNaN(cpx) && !Number.isNaN(cpy) && !Number.isNaN(cpz),
      `Identical point [${pt.join(',')}] produces non-NaN CP`);
    assert(Number.isFinite(cpx) && Number.isFinite(cpy) && Number.isFinite(cpz),
      `Identical point [${pt.join(',')}] produces finite CP`);

    const midRadius = Math.hypot(pt[0], pt[2]);
    const cpRadius = Math.hypot(cpx, cpz);
    const diff = Math.abs(cpRadius - (midRadius + 18.0));
    assert(diff < 1e-3, `Identical point [${pt.join(',')}] CP radius invariant`, `diff=${diff.toExponential(3)}`);
  }
}

// 1.2 Midpoint on central Y-axis (Mx = 0, Mz = 0)
{
  const zeroMidpointPairs: [ [number, number, number], [number, number, number] ][] = [
    [ [50, 10, 0], [-50, 10, 0] ],         // X-axis reflection
    [ [0, 20, 50], [0, 20, -50] ],         // Z-axis reflection
    [ [30, -5, -30], [-30, -5, 30] ],      // Diagonal reflection
    [ [0, 40, 0], [0, -40, 0] ],           // Both on Y-axis (origin midpoint)
    [ [0.0000001, 10, 0], [-0.0000001, 10, 0] ], // Sub-epsilon reflection
  ];

  for (let idx = 0; idx < zeroMidpointPairs.length; idx++) {
    const [pSrc, pDst] = zeroMidpointPairs[idx];
    const [cpx, cpy, cpz] = calculateBezierControlPoint(pSrc, pDst, 18.0);

    const mx = (pSrc[0] + pDst[0]) * 0.5;
    const mz = (pSrc[2] + pDst[2]) * 0.5;
    const midRadius = Math.hypot(mx, mz);
    const cpRadius = Math.hypot(cpx, cpz);

    assert(!Number.isNaN(cpx) && !Number.isNaN(cpy) && !Number.isNaN(cpz),
      `Zero midpoint pair #${idx + 1} produces non-NaN CP`);
    assert(Number.isFinite(cpx) && Number.isFinite(cpy) && Number.isFinite(cpz),
      `Zero midpoint pair #${idx + 1} produces finite CP`);
    assert(cpRadius >= 17.999 && cpRadius <= 18.001,
      `Zero midpoint pair #${idx + 1} arches outward by 18.0 units`, `cpRadius=${cpRadius.toFixed(6)}`);
  }
}

// 1.3 Collinear points with origin
{
  const collinearPairs: [ [number, number, number], [number, number, number] ][] = [
    [ [10, 0, 10], [30, 0, 30] ],
    [ [-20, 15, -40], [-5, 10, -10] ],
    [ [15, -10, 0], [45, -10, 0] ],
  ];

  for (let idx = 0; idx < collinearPairs.length; idx++) {
    const [pSrc, pDst] = collinearPairs[idx];
    const [cpx, cpy, cpz] = calculateBezierControlPoint(pSrc, pDst, 18.0);
    const mx = (pSrc[0] + pDst[0]) * 0.5;
    const mz = (pSrc[2] + pDst[2]) * 0.5;
    const midRadius = Math.hypot(mx, mz);
    const cpRadius = Math.hypot(cpx, cpz);
    const diff = Math.abs(cpRadius - (midRadius + 18.0));
    assert(diff < 1e-4, `Collinear pair #${idx + 1} satisfies CP radius invariant`, `diff=${diff.toExponential(3)}`);
  }
}

// 1.4 Extreme magnitudes (huge coordinates & tiny epsilon boundary)
{
  // Huge coordinates
  const hugeP1: [number, number, number] = [1e6, 1e6, 1e6];
  const hugeP2: [number, number, number] = [1e6 + 50, 1e6, 1e6 - 50];
  const [hx, hy, hz] = calculateBezierControlPoint(hugeP1, hugeP2, 18.0);
  assert(Number.isFinite(hx) && Number.isFinite(hy) && Number.isFinite(hz),
    'Extreme large magnitude coordinates (1e6) produce finite CP');

  const hugeMidRadius = Math.hypot((hugeP1[0] + hugeP2[0]) * 0.5, (hugeP1[2] + hugeP2[2]) * 0.5);
  const hugeCpRadius = Math.hypot(hx, hz);
  assert(Math.abs(hugeCpRadius - (hugeMidRadius + 18.0)) < 1e-2,
    'Extreme magnitude coordinates satisfy CP radius invariant');

  // Negative extreme coordinates
  const negP1: [number, number, number] = [-5000, -2000, -3000];
  const negP2: [number, number, number] = [-5050, -2000, -2950];
  const [nx, ny, nz] = calculateBezierControlPoint(negP1, negP2, 18.0);
  assert(Number.isFinite(nx) && Number.isFinite(ny) && Number.isFinite(nz),
    'Negative magnitude coordinates produce finite CP');
}

// 1.5 Bezier curve evaluation at boundaries t=0, t=0.5, t=1
{
  const p0: [number, number, number] = [20, 10, 30];
  const p1: [number, number, number] = [40, 10, 50];
  const p2: [number, number, number] = [-10, 20, 40];

  const at0 = sampleQuadraticBezier(p0, p1, p2, 0.0);
  assert(Math.hypot(at0[0] - p0[0], at0[1] - p0[1], at0[2] - p0[2]) < 1e-6,
    'Quadratic Bezier sample at t=0 matches p0 exactly');

  const at1 = sampleQuadraticBezier(p0, p1, p2, 1.0);
  assert(Math.hypot(at1[0] - p2[0], at1[1] - p2[1], at1[2] - p2[2]) < 1e-6,
    'Quadratic Bezier sample at t=1 matches p2 exactly');

  const atHalf = sampleQuadraticBezier(p0, p1, p2, 0.5);
  // Analytical midpoint for quadratic bezier: 0.25*p0 + 0.5*p1 + 0.25*p2
  const expectedHalf = [
    0.25 * p0[0] + 0.5 * p1[0] + 0.25 * p2[0],
    0.25 * p0[1] + 0.5 * p1[1] + 0.25 * p2[1],
    0.25 * p0[2] + 0.5 * p1[2] + 0.25 * p2[2],
  ];
  assert(Math.hypot(atHalf[0] - expectedHalf[0], atHalf[1] - expectedHalf[1], atHalf[2] - expectedHalf[2]) < 1e-6,
    'Quadratic Bezier sample at t=0.5 matches analytical midpoint');
}

// 1.6 Buffer Writer robustness under invalid indices & malformed arrays
{
  const N = 5;
  const worldPos = new Float32Array(N * 3);
  const outPos = new Float32Array(5 * 40 * 2 * 3);
  const outCol = new Float32Array(5 * 40 * 2 * 3);

  // Negative hover index check
  const v1 = writeNeighborSplinesBuffer(-1, [1, 2], worldPos, outPos, outCol);
  if (v1 !== 0 || Number.isNaN(outPos[0])) {
    console.error(`❌ [BUG CONFIRMED] writeNeighborSplinesBuffer(-1, ...) does not guard hoveredIndex: wrote ${v1} vertices with outPos[0]=${outPos[0]} (NaN)`);
    testFailCount++;
  } else {
    assert(v1 === 0, 'writeNeighborSplinesBuffer handles negative hoveredIndex without throwing');
  }

  // Out-of-bounds hover index check
  const v2 = writeNeighborSplinesBuffer(999, [1, 2], worldPos, outPos, outCol);
  if (v2 !== 0 || Number.isNaN(outPos[0])) {
    console.error(`❌ [BUG CONFIRMED] writeNeighborSplinesBuffer(999, ...) does not guard hoveredIndex >= N: wrote ${v2} vertices with outPos[0]=${outPos[0]} (NaN)`);
    testFailCount++;
  } else {
    assert(v2 === 0, 'writeNeighborSplinesBuffer handles out-of-bounds hoveredIndex without throwing');
  }

  // Empty neighbors array
  const v3 = writeNeighborSplinesBuffer(0, [], worldPos, outPos, outCol);
  assert(v3 === 0, 'writeNeighborSplinesBuffer handles empty neighbor list');

  // Self-loop and invalid neighbor indices
  const v4 = writeNeighborSplinesBuffer(2, [2, -1, 9999, 1], worldPos, outPos, outCol);
  // Only neighbor 1 should be written (1 curve * 40 segments * 2 vertices = 80 vertices)
  assert(v4 === 80, 'writeNeighborSplinesBuffer safely skips self-loops, negative, and out-of-bounds neighbors', `vertices=${v4}`);
}

// ============================================================================
// PART 2: Invariant Verification Across 1,000 Random Point Pairs
// ============================================================================
console.log('\n--- PART 2: Invariant Verification Across 1,000 Random Point Pairs ---');
{
  const NUM_PAIRS = 1000;
  let maxDiffGeneral = 0;
  let sumDiffGeneral = 0;
  let countStrictGeneral = 0;

  // LCG pseudo-random generator for 100% deterministic reproducibility
  let seed = 42;
  function lcg(): number {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  }

  // Suite A: 1,000 pairs across general 3D space [-100, 100]
  for (let i = 0; i < NUM_PAIRS; i++) {
    const sx = (lcg() - 0.5) * 200;
    const sy = (lcg() - 0.5) * 200;
    const sz = (lcg() - 0.5) * 200;

    const tx = (lcg() - 0.5) * 200;
    const ty = (lcg() - 0.5) * 200;
    const tz = (lcg() - 0.5) * 200;

    const [cpx, cpy, cpz] = calculateBezierControlPoint([sx, sy, sz], [tx, ty, tz], 18.0);

    const mx = (sx + tx) * 0.5;
    const mz = (sz + tz) * 0.5;
    const midRadius = Math.hypot(mx, mz);
    const cpRadius = Math.hypot(cpx, cpz);

    const diff = Math.abs(cpRadius - (midRadius + 18.0));
    if (diff > maxDiffGeneral) maxDiffGeneral = diff;
    sumDiffGeneral += diff;

    // Strict invariant: CP_radius == M_radius + 18.0 (within numerical tolerance 1e-3)
    if (diff < 1e-3) countStrictGeneral++;
  }

  const avgDiffGeneral = sumDiffGeneral / NUM_PAIRS;
  console.log(`[INFO] General 1,000 pairs: Max diff = ${maxDiffGeneral.toExponential(4)}, Avg diff = ${avgDiffGeneral.toExponential(4)}`);
  assert(countStrictGeneral === NUM_PAIRS,
    `1,000 general point pairs satisfy CP_radius == M_radius + 18.0000`,
    `Pass rate: ${countStrictGeneral}/${NUM_PAIRS}, max error: ${maxDiffGeneral.toExponential(4)}`);

  // Suite B: 1,000 pairs adhering strictly to the Conical Layout Domain (R in [12, 85], Y in [-100, 100])
  let maxDiffConical = 0;
  let countStrictConical = 0;

  for (let i = 0; i < NUM_PAIRS; i++) {
    const r1 = 12.0 + lcg() * (85.0 - 12.0);
    const theta1 = lcg() * Math.PI * 2;
    const sx = r1 * Math.cos(theta1) + (lcg() - 0.5) * 10;
    const sy = (lcg() - 0.5) * 200;
    const sz = r1 * Math.sin(theta1) + (lcg() - 0.5) * 10;

    const r2 = 12.0 + lcg() * (85.0 - 12.0);
    const theta2 = lcg() * Math.PI * 2;
    const tx = r2 * Math.cos(theta2) + (lcg() - 0.5) * 10;
    const ty = (lcg() - 0.5) * 200;
    const tz = r2 * Math.sin(theta2) + (lcg() - 0.5) * 10;

    const [cpx, cpy, cpz] = calculateBezierControlPoint([sx, sy, sz], [tx, ty, tz], 18.0);

    const mx = (sx + tx) * 0.5;
    const mz = (sz + tz) * 0.5;
    const midRadius = Math.hypot(mx, mz);
    const cpRadius = Math.hypot(cpx, cpz);

    const diff = Math.abs(cpRadius - (midRadius + 18.0));
    if (diff > maxDiffConical) maxDiffConical = diff;
    if (diff < 1e-4) countStrictConical++;
  }

  console.log(`[INFO] Conical domain 1,000 pairs: Max diff = ${maxDiffConical.toExponential(4)}`);
  assert(countStrictConical === NUM_PAIRS,
    `1,000 Conical domain point pairs satisfy CP_radius == M_radius + 18.0000`,
    `Pass rate: ${countStrictConical}/${NUM_PAIRS}, max error: ${maxDiffConical.toExponential(4)}`);
}

// ============================================================================
// PART 3: High-Volume BVH Raycast Latency Benchmarking (500 Rays on Real Data)
// ============================================================================
console.log('\n--- PART 3: BVH Raycast Latency Benchmarking (500 Rays against 129,971 Real Wines) ---');

const binPath = path.resolve('public/wine_data.bin');
if (!fs.existsSync(binPath)) {
  throw new Error(`Real dataset wine_data.bin not found at ${binPath}`);
}

const rawBuffer = fs.readFileSync(binPath);
const arrayBuffer = rawBuffer.buffer.slice(
  rawBuffer.byteOffset,
  rawBuffer.byteOffset + rawBuffer.byteLength
);
const header = parseBinaryHeader(arrayBuffer);
const datasetViews = createDatasetViews(arrayBuffer, header);

console.log(`[DATASET] Loaded 129,971 records, clusterCount = ${header.clusterCount}`);

// Compute world positions using conical layout
const clusterCentersFlat = computeClusterCentersFlat(header.clusterCount);
const realWorldPositions = computeWorldPositions(
  datasetViews.positions,
  datasetViews.clusters,
  clusterCentersFlat
);

// Build two-phase spatial acceleration index
const tBuildStart = performance.now();
const spatialIndex = buildClusterSpatialIndex(
  realWorldPositions,
  datasetViews.clusters,
  header.clusterCount,
  25.0
);
const buildTimeMs = performance.now() - tBuildStart;
console.log(`[INDEX] Built two-phase BVH spatial index in ${buildTimeMs.toFixed(2)} ms`);
assert(spatialIndex.entries.length === header.clusterCount,
  `Spatial index contains ${header.clusterCount} cluster BVH entries`);

// Generate 500 rays:
// - 250 targeted rays aimed directly at randomly chosen wine instances
// - 150 near-miss rays intersecting cluster spheres
// - 100 grazing/miss rays passing outside all cluster spheres
const NUM_BENCHMARK_RAYS = 500;
const testRays: THREE.Raycaster[] = [];

let seedR = 12345;
function lcgR(): number {
  seedR = (seedR * 1664525 + 1013904223) >>> 0;
  return seedR / 4294967296;
}

// 1. 250 Targeted rays
for (let i = 0; i < 250; i++) {
  const targetIdx = Math.floor(lcgR() * header.recordCount);
  const tx = realWorldPositions[targetIdx * 3 + 0];
  const ty = realWorldPositions[targetIdx * 3 + 1];
  const tz = realWorldPositions[targetIdx * 3 + 2];

  // Ray origin slightly offset along Z/X pointing towards the target
  const origin = new THREE.Vector3(tx + (lcgR() - 0.5) * 5, ty + (lcgR() - 0.5) * 5, tz - 40);
  const target = new THREE.Vector3(tx, ty, tz);
  const dir = target.clone().sub(origin).normalize();

  testRays.push(new THREE.Raycaster(origin, dir, 0.1, 200));
}

// 2. 150 Near-miss rays into cluster bounding spheres
for (let i = 0; i < 150; i++) {
  const clusterIdx = Math.floor(lcgR() * header.clusterCount);
  const entry = spatialIndex.entries[clusterIdx];
  const center = entry.sphere.center;

  // Aim towards cluster center with offset
  const origin = new THREE.Vector3(center.x + 50, center.y + (lcgR() - 0.5) * 10, center.z + 50);
  const target = new THREE.Vector3(center.x + (lcgR() - 0.5) * 30, center.y + (lcgR() - 0.5) * 30, center.z + (lcgR() - 0.5) * 30);
  const dir = target.clone().sub(origin).normalize();

  testRays.push(new THREE.Raycaster(origin, dir, 0.1, 300));
}

// 3. 100 Miss rays well outside the bounding spheres
for (let i = 0; i < 100; i++) {
  const origin = new THREE.Vector3(250 + lcgR() * 50, 250 + lcgR() * 50, 250 + lcgR() * 50);
  const dir = new THREE.Vector3(0, 1, 0); // Pointing straight up away from cone

  testRays.push(new THREE.Raycaster(origin, dir, 0.1, 500));
}

assert(testRays.length === NUM_BENCHMARK_RAYS, `Constructed ${NUM_BENCHMARK_RAYS} test rays for latency benchmarking`);

// Warm up JIT compiler
for (let w = 0; w < 20; w++) {
  raycastTwoPhase(
    testRays[w % testRays.length],
    spatialIndex,
    datasetViews.scores,
    datasetViews.prices,
    datasetViews.clusters,
    datasetViews.regions,
    {},
    0.65
  );
}

// Execute benchmark with individual timing per raycast
const latenciesMs: number[] = new Array(NUM_BENCHMARK_RAYS);
let hitCount = 0;

const tBenchStart = performance.now();
for (let r = 0; r < NUM_BENCHMARK_RAYS; r++) {
  const t0 = performance.now();
  const hit = raycastTwoPhase(
    testRays[r],
    spatialIndex,
    datasetViews.scores,
    datasetViews.prices,
    datasetViews.clusters,
    datasetViews.regions,
    {},
    1.2
  );
  latenciesMs[r] = performance.now() - t0;
  if (hit !== null) hitCount++;
}
const totalBenchMs = performance.now() - tBenchStart;

latenciesMs.sort((a, b) => a - b);
const avgLatencyMs = totalBenchMs / NUM_BENCHMARK_RAYS;
const p50LatencyMs = latenciesMs[Math.floor(NUM_BENCHMARK_RAYS * 0.50)];
const p95LatencyMs = latenciesMs[Math.floor(NUM_BENCHMARK_RAYS * 0.95)];
const p99LatencyMs = latenciesMs[Math.floor(NUM_BENCHMARK_RAYS * 0.99)];
const maxLatencyMs = latenciesMs[NUM_BENCHMARK_RAYS - 1];

console.log(`\n[BENCHMARK RESULTS across ${NUM_BENCHMARK_RAYS} rays against 129,971 instances]:`);
console.log(`  - Total execution time:  ${totalBenchMs.toFixed(3)} ms`);
console.log(`  - Average latency:       ${avgLatencyMs.toFixed(4)} ms (< 0.1 ms contract)`);
console.log(`  - Median (P50) latency:  ${p50LatencyMs.toFixed(4)} ms`);
console.log(`  - 95th percentile (P95): ${p95LatencyMs.toFixed(4)} ms`);
console.log(`  - 99th percentile (P99): ${p99LatencyMs.toFixed(4)} ms`);
console.log(`  - Max latency:           ${maxLatencyMs.toFixed(4)} ms`);
console.log(`  - Detected hits:         ${hitCount} / ${NUM_BENCHMARK_RAYS}`);

assert(avgLatencyMs < 0.1,
  `Average BVH raycast latency is strictly < 0.1 ms`,
  `Observed avg = ${avgLatencyMs.toFixed(4)} ms / raycast`);

// ============================================================================
// PART 4: Filter Boundary Culling Stress Testing
// ============================================================================
console.log('\n--- PART 4: Filter Boundary Culling Stress Testing ---');

// 4.1 Score boundary culling: instances with score < minScore must NEVER be returned
{
  const minScore = 94.0;
  const maxScore = 100.0;
  const filter = { scoreRange: [minScore, maxScore] as [number, number] };

  // Find 20 instances that have score < minScore (e.g. 80..93)
  const belowThresholdIndices: number[] = [];
  for (let i = 0; i < header.recordCount && belowThresholdIndices.length < 20; i++) {
    if (datasetViews.scores[i] < minScore) {
      belowThresholdIndices.push(i);
    }
  }

  let falsePositiveHits = 0;
  for (const idx of belowThresholdIndices) {
    const tx = realWorldPositions[idx * 3 + 0];
    const ty = realWorldPositions[idx * 3 + 1];
    const tz = realWorldPositions[idx * 3 + 2];

    // Aim ray directly through this exact node
    const ray = new THREE.Raycaster(
      new THREE.Vector3(tx, ty, tz - 20),
      new THREE.Vector3(0, 0, 1),
      0.1,
      100
    );

    const hit = raycastTwoPhase(
      ray,
      spatialIndex,
      datasetViews.scores,
      datasetViews.prices,
      datasetViews.clusters,
      datasetViews.regions,
      filter,
      1.5
    );

    if (hit !== null) {
      const hitScore = datasetViews.scores[hit.instanceId];
      if (hitScore < minScore) {
        falsePositiveHits++;
      }
    }
  }

  assert(falsePositiveHits === 0,
    `Zero instances with score < ${minScore} returned as raycast hits`,
    `Violations: ${falsePositiveHits}`);
}

// 4.2 Price boundary culling: instances with price < minPrice must NEVER be returned
{
  const minPrice = 80.0;
  const maxPrice = 500.0;
  const filter = { priceRange: [minPrice, maxPrice] as [number, number] };

  // Find 20 instances that have price < minPrice (e.g. $10..$75)
  const belowPriceIndices: number[] = [];
  for (let i = 0; i < header.recordCount && belowPriceIndices.length < 20; i++) {
    if (datasetViews.prices[i] < minPrice) {
      belowPriceIndices.push(i);
    }
  }

  let falsePositiveHits = 0;
  for (const idx of belowPriceIndices) {
    const tx = realWorldPositions[idx * 3 + 0];
    const ty = realWorldPositions[idx * 3 + 1];
    const tz = realWorldPositions[idx * 3 + 2];

    const ray = new THREE.Raycaster(
      new THREE.Vector3(tx, ty, tz - 20),
      new THREE.Vector3(0, 0, 1),
      0.1,
      100
    );

    const hit = raycastTwoPhase(
      ray,
      spatialIndex,
      datasetViews.scores,
      datasetViews.prices,
      datasetViews.clusters,
      datasetViews.regions,
      filter,
      1.5
    );

    if (hit !== null) {
      const hitPrice = datasetViews.prices[hit.instanceId];
      if (hitPrice < minPrice || hitPrice > maxPrice) {
        falsePositiveHits++;
      }
    }
  }

  assert(falsePositiveHits === 0,
    `Zero instances with price < $${minPrice} or price > $${maxPrice} returned as raycast hits`,
    `Violations: ${falsePositiveHits}`);
}

// 4.3 Multi-Criteria Random Stress Invariant:
// For 500 random rays under strict compound filter, 100% of returned hits MUST satisfy all criteria
{
  const testFilter = {
    scoreRange: [91.0, 95.0] as [number, number],
    priceRange: [35.0, 95.0] as [number, number],
    selectedCluster: 1,
  };

  let totalHits = 0;
  let invalidHits = 0;

  for (let r = 0; r < 500; r++) {
    const hit = raycastTwoPhase(
      testRays[r],
      spatialIndex,
      datasetViews.scores,
      datasetViews.prices,
      datasetViews.clusters,
      datasetViews.regions,
      testFilter,
      2.0
    );

    if (hit !== null) {
      totalHits++;
      const id = hit.instanceId;
      const s = datasetViews.scores[id];
      const p = datasetViews.prices[id];
      const c = datasetViews.clusters[id];

      const valid =
        s >= testFilter.scoreRange[0] &&
        s <= testFilter.scoreRange[1] &&
        p >= testFilter.priceRange[0] &&
        p <= testFilter.priceRange[1] &&
        c === testFilter.selectedCluster;

      if (!valid) {
        invalidHits++;
        console.error(`Filter violation on instance ${id}: score=${s}, price=${p}, cluster=${c}`);
      }
    }
  }

  assert(invalidHits === 0,
    `Multi-criteria filter invariant: 100% of hits satisfy score in [91,95], price in [35,95], cluster=1`,
    `Total hits: ${totalHits}, Invalid: ${invalidHits}`);
}

// 4.4 Cluster culling Phase-1 bypass check
{
  // When selectedCluster is set to a cluster far away, candidateEntries in Phase 1
  // should strictly prune all other clusters
  const clusterFilter = { selectedCluster: 5 };
  // Find an instance in cluster 0
  let cluster0Instance = -1;
  for (let i = 0; i < header.recordCount; i++) {
    if (datasetViews.clusters[i] === 0) {
      cluster0Instance = i;
      break;
    }
  }

  const tx = realWorldPositions[cluster0Instance * 3 + 0];
  const ty = realWorldPositions[cluster0Instance * 3 + 1];
  const tz = realWorldPositions[cluster0Instance * 3 + 2];

  const rayAtCluster0 = new THREE.Raycaster(
    new THREE.Vector3(tx, ty, tz - 20),
    new THREE.Vector3(0, 0, 1),
    0.1,
    100
  );

  const hitCluster0 = raycastTwoPhase(
    rayAtCluster0,
    spatialIndex,
    datasetViews.scores,
    datasetViews.prices,
    datasetViews.clusters,
    datasetViews.regions,
    clusterFilter,
    2.0
  );

  assert(hitCluster0 === null,
    'Cluster 0 node is completely culled when selectedCluster=5',
    'hitCluster0 === null');
}

console.log('\n' + '='.repeat(80));
console.log(`CHALLENGER M4-1 ADVERSARIAL STRESS TEST COMPLETE:`);
console.log(`  Passed: ${testPassCount}`);
console.log(`  Failed: ${testFailCount}`);
console.log('='.repeat(80));

if (testFailCount > 0) {
  process.exit(1);
} else {
  process.exit(0);
}
