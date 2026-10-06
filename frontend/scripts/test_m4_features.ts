/**
 * frontend/scripts/test_m4_features.ts
 *
 * Automated Verification Script for Milestone 4 (Features 15–19):
 * 1. Feature 15: Two-Phase BVH Raycaster performance benchmark (<0.1ms).
 * 2. Feature 16: Outward Radial Bezier Arch math invariant & zero-allocation buffer writing.
 * 3. Feature 17 & 18: Non-linear price slider transfer function invertibility.
 * 4. Feature 19: Sensory Twin & Budget Dupe comparison logic.
 */

import * as THREE from 'three';
import {
  calculateBezierControlPoint,
  sampleQuadraticBezier,
  writeNeighborSplinesBuffer,
} from '../src/math/bezierSpline';
import {
  buildClusterSpatialIndex,
  raycastTwoPhase,
} from '../src/math/bvhRaycast';
import { sliderToPrice, priceToSlider } from '../src/components/overlay/FilterSliders';
import { computeTwinComparisons } from '../src/components/overlay/WineDetailsDrawer';
import type { WineDetail } from '../src/types/wine';

let passCount = 0;
let failCount = 0;

function assert(condition: boolean, message: string) {
  if (!condition) {
    console.error(`[FAIL] ${message}`);
    failCount++;
    throw new Error(message);
  } else {
    console.log(`[PASS] ${message}`);
    passCount++;
  }
}

console.log('='.repeat(70));
console.log('STARTING MILESTONE 4 TEST VERIFICATION SUITE');
console.log('='.repeat(70));

// --- 1. Test Bezier Math & Outward Radial Arch Contract ---
console.log('\n--- 1. Testing Feature 16: Bezier Spline Math Invariants ---');
{
  const pSource: [number, number, number] = [30.0, 10.0, 20.0];
  const pTarget: [number, number, number] = [-20.0, 15.0, 35.0];
  const hArch = 18.0;

  const [cpx, cpy, cpz] = calculateBezierControlPoint(pSource, pTarget, hArch);

  const mx = (pSource[0] + pTarget[0]) * 0.5;
  const mz = (pSource[2] + pTarget[2]) * 0.5;
  const midRadius = Math.hypot(mx, mz);
  const cpRadius = Math.hypot(cpx, cpz);

  assert(cpRadius > midRadius, `CP radius (${cpRadius.toFixed(4)}) must exceed midpoint radius (${midRadius.toFixed(4)})`);
  const diff = Math.abs(cpRadius - (midRadius + hArch));
  assert(diff < 0.05, `CP radius must equal midRadius + 18.0 (diff=${diff.toFixed(6)})`);

  // Sample Bezier curve
  const at0 = sampleQuadraticBezier(pSource, [cpx, cpy, cpz], pTarget, 0.0);
  assert(Math.abs(at0[0] - pSource[0]) < 1e-4 && Math.abs(at0[1] - pSource[1]) < 1e-4, 'Curve at t=0 matches source');

  const at1 = sampleQuadraticBezier(pSource, [cpx, cpy, cpz], pTarget, 1.0);
  assert(Math.abs(at1[0] - pTarget[0]) < 1e-4 && Math.abs(at1[1] - pTarget[1]) < 1e-4, 'Curve at t=1 matches target');

  // Test zero-allocation buffer writer
  const N = 10;
  const worldPos = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    worldPos[i * 3 + 0] = (i - 5) * 10;
    worldPos[i * 3 + 1] = i * 2;
    worldPos[i * 3 + 2] = (i + 1) * 8;
  }

  const outPos = new Float32Array(5 * 40 * 2 * 3);
  const outCol = new Float32Array(5 * 40 * 2 * 3);
  const neighborIndices = [1, 2, 3, 4, 5];

  const vertexCount = writeNeighborSplinesBuffer(0, neighborIndices, worldPos, outPos, outCol, 40, 18.0);
  assert(vertexCount === 5 * 40 * 2, `writeNeighborSplinesBuffer wrote ${vertexCount} vertices (expected ${5 * 40 * 2})`);
  assert(outPos[0] === worldPos[0] && outPos[1] === worldPos[1] && outPos[2] === worldPos[2], 'Buffer start matches source coordinates');
}

// --- 2. Test Two-Phase BVH Raycaster & Performance Benchmark ---
console.log('\n--- 2. Testing Feature 15: Accelerated Two-Phase Raycaster ---');
{
  const N = 50000;
  const k = 10;
  const worldPos = new Float32Array(N * 3);
  const clusterIds = new Uint16Array(N);
  const regionIds = new Uint16Array(N);
  const scores = new Float32Array(N);
  const prices = new Float32Array(N);

  for (let i = 0; i < N; i++) {
    const c = i % k;
    clusterIds[i] = c;
    regionIds[i] = i % 100;
    scores[i] = 80 + (i % 21);
    prices[i] = 10 + (i % 200);

    // Cluster center with some spread
    const cx = Math.cos((c * 137.5 * Math.PI) / 180) * 40;
    const cy = (c - 5) * 15;
    const cz = Math.sin((c * 137.5 * Math.PI) / 180) * 40;

    worldPos[i * 3 + 0] = cx + ((i % 17) - 8) * 1.5;
    worldPos[i * 3 + 1] = cy + ((i % 13) - 6) * 1.5;
    worldPos[i * 3 + 2] = cz + ((i % 19) - 9) * 1.5;
  }

  const tStartBuild = performance.now();
  const spatialIndex = buildClusterSpatialIndex(worldPos, clusterIds, k, 25.0);
  const buildTime = performance.now() - tStartBuild;
  console.log(`[INFO] Spatial Index built in ${buildTime.toFixed(2)} ms for ${N} instances across ${k} clusters`);
  assert(spatialIndex.entries.length === k, `Index has ${k} macro cluster entries`);

  // Target instance 0
  const targetX = worldPos[0];
  const targetY = worldPos[1];
  const targetZ = worldPos[2];

  const raycaster = new THREE.Raycaster(
    new THREE.Vector3(targetX, targetY, targetZ - 50),
    new THREE.Vector3(0, 0, 1),
    0.1,
    200
  );

  // Performance benchmark: 100 raycast queries
  const NUM_QUERIES = 100;
  const tStartRaycast = performance.now();
  let hits = 0;
  for (let q = 0; q < NUM_QUERIES; q++) {
    const hit = raycastTwoPhase(
      raycaster,
      spatialIndex,
      scores,
      prices,
      clusterIds,
      regionIds,
      {},
      2.0
    );
    if (hit) hits++;
  }
  const totalRaycastMs = performance.now() - tStartRaycast;
  const avgMs = totalRaycastMs / NUM_QUERIES;

  console.log(`[INFO] ${NUM_QUERIES} raycasts executed in ${totalRaycastMs.toFixed(3)} ms (average: ${avgMs.toFixed(4)} ms per raycast)`);
  assert(hits === NUM_QUERIES, `All queries detected hits (${hits}/${NUM_QUERIES})`);
  assert(avgMs < 0.1, `Raycast latency (${avgMs.toFixed(4)} ms) is strictly < 0.1 ms (Feature 15 contract satisfied)`);

  // Filter test: filtered-out instances are ignored
  const hitFilteredOut = raycastTwoPhase(
    raycaster,
    spatialIndex,
    scores,
    prices,
    clusterIds,
    regionIds,
    { scoreRange: [99, 100] }, // Instance 0 has score 80
    2.0
  );
  assert(hitFilteredOut === null, 'Filtered-out instances cannot be hit by raycaster');
}

// --- 3. Test Filter Sliders Transfer Function ---
console.log('\n--- 3. Testing Feature 17 & 18: Slider Transfer Functions ---');
{
  const testPrices = [4, 15, 25, 50, 100, 250, 500, 1200, 3300];
  for (const price of testPrices) {
    const norm = priceToSlider(price, 4, 3300);
    const recovered = sliderToPrice(norm, 4, 3300);
    const err = Math.abs(recovered - price);
    assert(err <= 2, `priceToSlider -> sliderToPrice invertibility for $${price} (recovered: $${recovered}, err: ${err})`);
  }
}

// --- 4. Test Sensory Twin & Budget Dupe Logic ---
console.log('\n--- 4. Testing Feature 19: Sensory Twins & Budget Dupes ---');
{
  const currentWine: WineDetail = {
    id: 100,
    title: 'Expensive Napa Valley Reserve Cabernet',
    winery: 'Napa Estate',
    variety: 'Cabernet Sauvignon',
    points: 92,
    price: 150.0,
    cluster_id: 5,
    region_id: 10,
    description: 'Rich blackberry and cassis with toasted french oak notes.',
    aroma_tags: ['blackberry', 'cassis', 'oak'],
  };

  const twins: WineDetail[] = [
    {
      id: 101,
      title: 'Paso Robles Budget Dupe Cabernet',
      winery: 'Paso Cellars',
      variety: 'Cabernet Sauvignon',
      points: 93, // higher points!
      price: 35.0, // much cheaper!
      cluster_id: 5,
      region_id: 12,
      description: 'Intense blackberry, plum and oak aromas.',
      aroma_tags: ['blackberry', 'plum', 'oak'],
    },
    {
      id: 102,
      title: 'Alexander Valley Cheaper Twin',
      winery: 'Valley Vineyards',
      variety: 'Cabernet Sauvignon',
      points: 90, // lower points
      price: 45.0, // cheaper
      cluster_id: 5,
      region_id: 15,
      description: 'Dark fruit and cedar notes.',
      aroma_tags: ['cedar'],
    },
    {
      id: 103,
      title: 'Bordeaux Premier Grand Cru',
      winery: 'Chateau Grand',
      variety: 'Bordeaux Blend',
      points: 96, // higher points
      price: 450.0, // more expensive
      cluster_id: 5,
      region_id: 20,
      description: 'Cassis and tobacco leaves.',
      aroma_tags: ['cassis', 'tobacco'],
    },
  ];

  const comps = computeTwinComparisons(currentWine, twins);
  assert(comps.length === 3, 'Computed 3 comparisons');

  // Twin 0 should be Super Budget Dupe
  assert(comps[0].isBudgetDupe === true, 'Twin 101 is marked as Budget Dupe');
  assert(comps[0].priceDelta === -115.0, 'Twin 101 saves $115');
  assert(comps[0].scoreDelta === 1, 'Twin 101 has +1 point upgrade');

  // Twin 1 should be Cheaper but not Budget Dupe (lower points)
  assert(comps[1].isBudgetDupe === false, 'Twin 102 is not a Budget Dupe');
  assert(comps[1].isCheaper === true, 'Twin 102 is cheaper');

  // Twin 2 should be more expensive
  assert(comps[2].isBudgetDupe === false, 'Twin 103 is not a Budget Dupe');
  assert(comps[2].isCheaper === false, 'Twin 103 is not cheaper');
  assert(comps[2].scoreDelta === 4, 'Twin 103 has +4 points upgrade');
}

console.log('\n' + '='.repeat(70));
console.log(`MILESTONE 4 TEST VERIFICATION COMPLETE: ${passCount} PASSED, ${failCount} FAILED`);
console.log('='.repeat(70));
