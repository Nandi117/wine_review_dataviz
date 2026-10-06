/**
 * frontend/scripts/test_challenger_m4_it3_stress.ts
 *
 * Empirical Challenger M4 Iteration 3:
 * Exhaustive Stress Test for Sentinel, Non-Integer, Float, Infinite, and Corrupt Inputs
 * on writeNeighborSplinesBuffer and NeighborSplines component guard.
 */

import { writeNeighborSplinesBuffer, DEFAULT_SEGMENTS_PER_CURVE, DEFAULT_ARCH_HEIGHT } from '../src/math/bezierSpline';

console.log('='.repeat(80));
console.log('CHALLENGER M4 ITERATION 3: EXHAUSTIVE EMPIRICAL STRESS TEST');
console.log('='.repeat(80));

const RECORD_COUNT = 129971;
const realWorldPositions = new Float32Array(RECORD_COUNT * 3);
for (let i = 0; i < realWorldPositions.length; i++) {
  realWorldPositions[i] = ((i * 17) % 500) - 250;
}

const outPositions = new Float32Array(5 * DEFAULT_SEGMENTS_PER_CURVE * 2 * 3);
const outColors = new Float32Array(5 * DEFAULT_SEGMENTS_PER_CURVE * 2 * 3);
const validNeighbors = [10, 20, 30, 40, 50];

function checkBufferForNaN(buf: Float32Array): boolean {
  for (let i = 0; i < buf.length; i++) {
    if (Number.isNaN(buf[i])) return true;
  }
  return false;
}

function checkBufferForInfinity(buf: Float32Array): boolean {
  for (let i = 0; i < buf.length; i++) {
    if (!Number.isFinite(buf[i])) return true;
  }
  return false;
}

let totalTests = 0;
let passedTests = 0;
let failedTests = 0;

function assert(condition: boolean, testId: string, desc: string, details?: string) {
  totalTests++;
  if (condition) {
    console.log(`✅ [PASS] ${testId}: ${desc}`);
    passedTests++;
  } else {
    console.error(`❌ [FAIL] ${testId}: ${desc} ${details ? `(${details})` : ''}`);
    failedTests++;
  }
}

// ============================================================================
// SUITE 1: hoveredIndex Invalid / Sentinel / Edge Values in writeNeighborSplinesBuffer
// ============================================================================
console.log('\n--- SUITE 1: hoveredIndex Edge Cases in writeNeighborSplinesBuffer ---');

const hoveredIndexCases: { id: string; val: any; label: string }[] = [
  { id: 'HOV-01', val: null, label: 'null' },
  { id: 'HOV-02', val: undefined, label: 'undefined' },
  { id: 'HOV-03', val: NaN, label: 'NaN' },
  { id: 'HOV-04', val: 1.5, label: 'Float: 1.5' },
  { id: 'HOV-05', val: -1.5, label: 'Negative float: -1.5' },
  { id: 'HOV-06', val: 0.1, label: 'Small float: 0.1' },
  { id: 'HOV-07', val: -0.0001, label: 'Negative tiny float: -0.0001' },
  { id: 'HOV-08', val: -1, label: 'Negative sentinel: -1' },
  { id: 'HOV-09', val: -999, label: 'Negative large: -999' },
  { id: 'HOV-10', val: -129971, label: 'Negative boundary: -129971' },
  { id: 'HOV-11', val: 129971, label: 'Exact upper bound N: 129971' },
  { id: 'HOV-12', val: 129972, label: 'Beyond upper bound: 129972' },
  { id: 'HOV-13', val: 1000000, label: 'Far out-of-bounds: 1,000,000' },
  { id: 'HOV-14', val: Infinity, label: '+Infinity' },
  { id: 'HOV-15', val: -Infinity, label: '-Infinity' },
  { id: 'HOV-16', val: Number.MAX_SAFE_INTEGER, label: 'MAX_SAFE_INTEGER' },
  { id: 'HOV-17', val: Number.MIN_SAFE_INTEGER, label: 'MIN_SAFE_INTEGER' },
  { id: 'HOV-18', val: '0' as any, label: 'String: "0"' },
  { id: 'HOV-19', val: '42' as any, label: 'String: "42"' },
  { id: 'HOV-20', val: true as any, label: 'Boolean: true' },
  { id: 'HOV-21', val: false as any, label: 'Boolean: false' },
  { id: 'HOV-22', val: {} as any, label: 'Object: {}' },
  { id: 'HOV-23', val: [] as any, label: 'Array: []' },
  { id: 'HOV-24', val: (() => 0) as any, label: 'Function: () => 0' },
];

for (const c of hoveredIndexCases) {
  outPositions.fill(0);
  outColors.fill(0);

  const vertexCount = writeNeighborSplinesBuffer(
    c.val,
    validNeighbors,
    realWorldPositions,
    outPositions,
    outColors
  );

  const hasNaN = checkBufferForNaN(outPositions) || checkBufferForNaN(outColors);
  const hasInf = checkBufferForInfinity(outPositions) || checkBufferForInfinity(outColors);

  assert(
    vertexCount === 0 && !hasNaN && !hasInf,
    c.id,
    `hoveredIndex = ${c.label} -> vertexCount=0, zero NaN/Inf`,
    `got vertexCount=${vertexCount}, hasNaN=${hasNaN}, hasInf=${hasInf}`
  );
}

// ============================================================================
// SUITE 2: Corrupt / Degenerate Neighbor Indices
// ============================================================================
console.log('\n--- SUITE 2: Corrupted / Degenerate Neighbor Lists in writeNeighborSplinesBuffer ---');

const corruptNeighborCases: { id: string; neighbors: any; expectedVertices: number; label: string }[] = [
  { id: 'NBR-01', neighbors: null as any, expectedVertices: 0, label: 'neighborIndices = null' },
  { id: 'NBR-02', neighbors: undefined as any, expectedVertices: 0, label: 'neighborIndices = undefined' },
  { id: 'NBR-03', neighbors: [], expectedVertices: 0, label: 'neighborIndices = [] (empty)' },
  { id: 'NBR-04', neighbors: [0], expectedVertices: 0, label: 'Only self-loop [0] when hoveredIndex=0' },
  { id: 'NBR-05', neighbors: [-1, -999, 129971, 1000000], expectedVertices: 0, label: 'All out-of-bounds neighbors' },
  { id: 'NBR-06', neighbors: [NaN, 1.5, Infinity, -Infinity, null, undefined], expectedVertices: 0, label: 'All non-integer/corrupt neighbors' },
  { id: 'NBR-07', neighbors: [NaN, 1, 1.5, 2, 3], expectedVertices: 3 * DEFAULT_SEGMENTS_PER_CURVE * 2, label: 'Mixed corrupt and 3 valid neighbors (in first 5)' },
  { id: 'NBR-08', neighbors: [1, 2, 3, 4, 5, 6, 7, 8], expectedVertices: 5 * DEFAULT_SEGMENTS_PER_CURVE * 2, label: 'More than 5 neighbors (capped at 5)' },
  { id: 'NBR-09', neighbors: [0, 1, 0, 2, 0], expectedVertices: 2 * DEFAULT_SEGMENTS_PER_CURVE * 2, label: 'Self-loops mixed with valid neighbors' },

];

for (const c of corruptNeighborCases) {
  outPositions.fill(0);
  outColors.fill(0);

  const vertexCount = writeNeighborSplinesBuffer(
    0, // hoveredIndex = 0
    c.neighbors,
    realWorldPositions,
    outPositions,
    outColors
  );

  const hasNaN = checkBufferForNaN(outPositions) || checkBufferForNaN(outColors);
  const hasInf = checkBufferForInfinity(outPositions) || checkBufferForInfinity(outColors);

  assert(
    vertexCount === c.expectedVertices && !hasNaN && !hasInf,
    c.id,
    `${c.label} -> vertexCount=${c.expectedVertices}, zero NaN/Inf`,
    `got vertexCount=${vertexCount}, hasNaN=${hasNaN}, hasInf=${hasInf}`
  );
}

// ============================================================================
// SUITE 3: Degenerate worldPositions Buffers
// ============================================================================
console.log('\n--- SUITE 3: Degenerate worldPositions in writeNeighborSplinesBuffer ---');

const bufferCases: { id: string; worldPos: any; label: string }[] = [
  { id: 'BUF-01', worldPos: null as any, label: 'worldPositions = null' },
  { id: 'BUF-02', worldPos: undefined as any, label: 'worldPositions = undefined' },
  { id: 'BUF-03', worldPos: new Float32Array(0), label: 'worldPositions = Float32Array(0)' },
  { id: 'BUF-04', worldPos: new Float32Array(2), label: 'worldPositions = Float32Array(2) (less than 3 floats)' },
];

for (const c of bufferCases) {
  outPositions.fill(0);
  outColors.fill(0);

  const vertexCount = writeNeighborSplinesBuffer(
    0,
    validNeighbors,
    c.worldPos,
    outPositions,
    outColors
  );

  const hasNaN = checkBufferForNaN(outPositions) || checkBufferForNaN(outColors);

  assert(
    vertexCount === 0 && !hasNaN,
    c.id,
    `${c.label} -> vertexCount=0, zero NaN`,
    `got vertexCount=${vertexCount}, hasNaN=${hasNaN}`
  );
}

// ============================================================================
// SUITE 4: NeighborSplines.tsx Component Guard Simulation with ALL edge cases
// ============================================================================
console.log('\n--- SUITE 4: NeighborSplines Component Guard Simulation ---');

function simulateComponentGuard(
  visible: boolean,
  hoveredIndex: any,
  neighborIndices: any,
  worldPositions: any
): { shouldRender: boolean; vertexCount: number; hasNaN: boolean } {
  // Mirror verbatim logic in frontend/src/components/canvas/NeighborSplines.tsx lines 115-131
  if (
    !visible ||
    hoveredIndex === null ||
    hoveredIndex === undefined ||
    typeof hoveredIndex !== 'number' ||
    !Number.isInteger(hoveredIndex) ||
    hoveredIndex < 0 ||
    hoveredIndex * 3 + 2 >= (worldPositions?.length ?? 0) ||
    !neighborIndices ||
    neighborIndices.length === 0 ||
    !worldPositions ||
    worldPositions.length === 0
  ) {
    return { shouldRender: false, vertexCount: 0, hasNaN: false };
  }

  outPositions.fill(0);
  outColors.fill(0);
  const vertexCount = writeNeighborSplinesBuffer(
    hoveredIndex,
    neighborIndices,
    worldPositions,
    outPositions,
    outColors
  );
  const hasNaN = checkBufferForNaN(outPositions) || checkBufferForNaN(outColors);

  return { shouldRender: true, vertexCount, hasNaN };
}

const componentTestEdgeCases = [
  ...hoveredIndexCases.map(c => ({
    id: `CMP-${c.id}`,
    label: `hoveredIndex = ${c.label}`,
    visible: true,
    hoveredIndex: c.val,
    neighborIndices: validNeighbors,
    worldPositions: realWorldPositions,
    expectedRender: false,
  })),
  {
    id: 'CMP-VIS-01',
    label: 'visible = false with valid inputs',
    visible: false,
    hoveredIndex: 10,
    neighborIndices: validNeighbors,
    worldPositions: realWorldPositions,
    expectedRender: false,
  },
  {
    id: 'CMP-BUF-01',
    label: 'worldPositions = empty Float32Array(0)',
    visible: true,
    hoveredIndex: 10,
    neighborIndices: validNeighbors,
    worldPositions: new Float32Array(0),
    expectedRender: false,
  },
  {
    id: 'CMP-NBR-01',
    label: 'neighborIndices = empty []',
    visible: true,
    hoveredIndex: 10,
    neighborIndices: [],
    worldPositions: realWorldPositions,
    expectedRender: false,
  },
  {
    id: 'CMP-VAL-01',
    label: 'Valid hoveredIndex=9, 5 valid neighbors [10, 20, 30, 40, 50]',
    visible: true,
    hoveredIndex: 9,
    neighborIndices: validNeighbors,
    worldPositions: realWorldPositions,
    expectedRender: true,
  },
];

for (const tc of componentTestEdgeCases) {
  const result = simulateComponentGuard(
    tc.visible,
    tc.hoveredIndex,
    tc.neighborIndices,
    tc.worldPositions
  );

  const matchesExpectation = tc.expectedRender
    ? (result.shouldRender === true && result.vertexCount === 5 * DEFAULT_SEGMENTS_PER_CURVE * 2 && !result.hasNaN)
    : (result.shouldRender === false && result.vertexCount === 0 && !result.hasNaN);

  assert(
    matchesExpectation,
    tc.id,
    `${tc.label} -> shouldRender=${tc.expectedRender}, vertexCount=${tc.expectedRender ? 400 : 0}`,
    `got shouldRender=${result.shouldRender}, vertexCount=${result.vertexCount}, hasNaN=${result.hasNaN}`
  );
}

// ============================================================================
// SUITE 5: Valid Curve Output Buffer Invariant Check
// ============================================================================
console.log('\n--- SUITE 5: Valid Curve Output Verification ---');

// Test that valid call produces proper vertices, no NaNs, and exactly matches vertex count
{
  outPositions.fill(0);
  outColors.fill(0);

  const vertexCount = writeNeighborSplinesBuffer(
    42,
    [100, 200, 300, 400, 500],
    realWorldPositions,
    outPositions,
    outColors
  );

  const expectedVertices = 5 * DEFAULT_SEGMENTS_PER_CURVE * 2; // 5 * 40 * 2 = 400
  const hasNaN = checkBufferForNaN(outPositions) || checkBufferForNaN(outColors);
  const hasInf = checkBufferForInfinity(outPositions) || checkBufferForInfinity(outColors);

  assert(
    vertexCount === expectedVertices,
    'VAL-01',
    `Valid hover (index=42, 5 neighbors) produces exactly ${expectedVertices} vertices`,
    `got ${vertexCount}`
  );

  assert(
    !hasNaN && !hasInf,
    'VAL-02',
    `Valid hover produces 0 NaN and 0 Inf in both positions and colors buffers`,
    `hasNaN=${hasNaN}, hasInf=${hasInf}`
  );

  // Check first segment endpoints: start should match pSource
  const h3 = 42 * 3;
  const pSourceX = realWorldPositions[h3 + 0];
  const pSourceY = realWorldPositions[h3 + 1];
  const pSourceZ = realWorldPositions[h3 + 2];

  const firstSegX = outPositions[0];
  const firstSegY = outPositions[1];
  const firstSegZ = outPositions[2];

  const sourceDiff = Math.abs(firstSegX - pSourceX) + Math.abs(firstSegY - pSourceY) + Math.abs(firstSegZ - pSourceZ);
  assert(
    sourceDiff < 1e-5,
    'VAL-03',
    `First segment start point matches pSource exactly (diff=${sourceDiff.toExponential(3)})`,
    `expected [${pSourceX}, ${pSourceY}, ${pSourceZ}], got [${firstSegX}, ${firstSegY}, ${firstSegZ}]`
  );
}

// ============================================================================
// SUMMARY
// ============================================================================
console.log('\n' + '='.repeat(80));
console.log('CHALLENGER M4 IT3 EXHAUSTIVE TEST SUMMARY:');
console.log(`  Total Executed Tests: ${totalTests}`);
console.log(`  Passed:               ${passedTests}`);
console.log(`  Failed:               ${failedTests}`);
console.log('='.repeat(80));

process.exit(failedTests > 0 ? 1 : 0);
