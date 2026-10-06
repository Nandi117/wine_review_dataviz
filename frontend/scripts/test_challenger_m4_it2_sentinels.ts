/**
 * frontend/scripts/test_challenger_m4_it2_sentinels.ts
 *
 * Empirical verification of boundary, sentinel, and degenerate inputs to
 * writeNeighborSplinesBuffer and NeighborSplines early-return condition.
 */

import { writeNeighborSplinesBuffer } from '../src/math/bezierSpline';

console.log('='.repeat(80));
console.log('CHALLENGER M4 IT2 EMPIRICAL ADVERSARIAL STRESS TEST');
console.log('='.repeat(80));

const RECORD_COUNT = 129971;
const realWorldPositions = new Float32Array(RECORD_COUNT * 3);
for (let i = 0; i < realWorldPositions.length; i++) {
  realWorldPositions[i] = (i % 100) * 1.5;
}

const outPositions = new Float32Array(5 * 40 * 2 * 3);
const outColors = new Float32Array(5 * 40 * 2 * 3);
const defaultNeighbors = [1, 2, 3, 4, 5];

function checkBufferForNaN(buf: Float32Array): boolean {
  for (let i = 0; i < buf.length; i++) {
    if (Number.isNaN(buf[i])) return true;
  }
  return false;
}

// ----------------------------------------------------------------------------
// TEST SUITE 1: writeNeighborSplinesBuffer direct sentinel inputs
// ----------------------------------------------------------------------------
console.log('\n--- SUITE 1: Direct writeNeighborSplinesBuffer Sentinel Tests ---');

interface TestCase {
  id: string;
  name: string;
  hoveredIndex: any;
  neighborIndices: any;
  worldPositions: any;
  expectedVertices: number;
}

const directTestCases: TestCase[] = [
  { id: 'DIR-01', name: 'hoveredIndex = -1 (standard unhovered sentinel)', hoveredIndex: -1, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions, expectedVertices: 0 },
  { id: 'DIR-02', name: 'hoveredIndex = -999 (negative out of bounds)', hoveredIndex: -999, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions, expectedVertices: 0 },
  { id: 'DIR-03', name: 'hoveredIndex = 129971 (exact upper bound N)', hoveredIndex: 129971, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions, expectedVertices: 0 },
  { id: 'DIR-04', name: 'hoveredIndex = 1000000 (far positive out of bounds)', hoveredIndex: 1000000, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions, expectedVertices: 0 },
  { id: 'DIR-05', name: 'hoveredIndex = null (falsy unhovered object)', hoveredIndex: null as any, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions, expectedVertices: 0 },
  { id: 'DIR-06', name: 'hoveredIndex = undefined (uninitialized hover)', hoveredIndex: undefined as any, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions, expectedVertices: 0 },
  { id: 'DIR-07', name: 'hoveredIndex = NaN (corrupted raycast index)', hoveredIndex: NaN, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions, expectedVertices: 0 },
  { id: 'DIR-08', name: 'empty worldPositions (Float32Array(0))', hoveredIndex: 0, neighborIndices: defaultNeighbors, worldPositions: new Float32Array(0), expectedVertices: 0 },
  { id: 'DIR-09', name: 'empty neighborIndices ([])', hoveredIndex: 0, neighborIndices: [], worldPositions: realWorldPositions, expectedVertices: 0 },
];

let directPassed = 0;
let directFailed = 0;

for (const tc of directTestCases) {
  outPositions.fill(0);
  outColors.fill(0);

  const vertexCount = writeNeighborSplinesBuffer(
    tc.hoveredIndex,
    tc.neighborIndices,
    tc.worldPositions,
    outPositions,
    outColors
  );

  const hasNaN = checkBufferForNaN(outPositions) || checkBufferForNaN(outColors);

  if (vertexCount !== tc.expectedVertices || hasNaN) {
    console.error(`❌ [FAIL] ${tc.id}: ${tc.name} -> wrote vertexCount=${vertexCount} (expected ${tc.expectedVertices}), hasNaN=${hasNaN}, outPos[0]=${outPositions[0]}`);
    directFailed++;
  } else {
    console.log(`✅ [PASS] ${tc.id}: ${tc.name} -> wrote vertexCount=0, zero NaN in buffers`);
    directPassed++;
  }
}

// ----------------------------------------------------------------------------
// TEST SUITE 2: NeighborSplines.tsx component guard simulation
// ----------------------------------------------------------------------------
console.log('\n--- SUITE 2: NeighborSplines Component Guard Simulation ---');

function simulateNeighborSplinesGuard(
  visible: boolean,
  hoveredIndex: any,
  neighborIndices: any,
  worldPositions: any
): { shouldRender: boolean; vertexCount: number; hasNaN: boolean } {
  // Verbatim condition from frontend/src/components/canvas/NeighborSplines.tsx lines 115-125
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

interface ComponentTestCase {
  id: string;
  name: string;
  visible: boolean;
  hoveredIndex: any;
  neighborIndices: any;
  worldPositions: any;
}

const componentTestCases: ComponentTestCase[] = [
  { id: 'CMP-01', name: 'hoveredIndex = -1', visible: true, hoveredIndex: -1, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions },
  { id: 'CMP-02', name: 'hoveredIndex = -999', visible: true, hoveredIndex: -999, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions },
  { id: 'CMP-03', name: 'hoveredIndex = 129971', visible: true, hoveredIndex: 129971, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions },
  { id: 'CMP-04', name: 'hoveredIndex = 1000000', visible: true, hoveredIndex: 1000000, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions },
  { id: 'CMP-05', name: 'hoveredIndex = null', visible: true, hoveredIndex: null, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions },
  { id: 'CMP-06', name: 'hoveredIndex = undefined', visible: true, hoveredIndex: undefined, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions },
  { id: 'CMP-07', name: 'hoveredIndex = NaN', visible: true, hoveredIndex: NaN, neighborIndices: defaultNeighbors, worldPositions: realWorldPositions },
  { id: 'CMP-08', name: 'empty worldPositions', visible: true, hoveredIndex: 0, neighborIndices: defaultNeighbors, worldPositions: new Float32Array(0) },
  { id: 'CMP-09', name: 'empty neighborIndices', visible: true, hoveredIndex: 0, neighborIndices: [], worldPositions: realWorldPositions },
];

let cmpPassed = 0;
let cmpFailed = 0;

for (const tc of componentTestCases) {
  const result = simulateNeighborSplinesGuard(
    tc.visible,
    tc.hoveredIndex,
    tc.neighborIndices,
    tc.worldPositions
  );

  if (result.shouldRender || result.vertexCount !== 0 || result.hasNaN) {
    console.error(`❌ [FAIL] ${tc.id}: ${tc.name} -> shouldRender=${result.shouldRender}, vertexCount=${result.vertexCount}, hasNaN=${result.hasNaN}`);
    cmpFailed++;
  } else {
    console.log(`✅ [PASS] ${tc.id}: ${tc.name} -> guarded successfully (shouldRender=false, vertices=0, zero NaN)`);
    cmpPassed++;
  }
}

// ----------------------------------------------------------------------------
// SUMMARY
// ----------------------------------------------------------------------------
console.log('\n' + '='.repeat(80));
console.log(`ADVERSARIAL STRESS TEST SUMMARY:`);
console.log(`  Suite 1 (Direct function call):    ${directPassed} PASSED, ${directFailed} FAILED`);
console.log(`  Suite 2 (Component guard path):    ${cmpPassed} PASSED, ${cmpFailed} FAILED`);
console.log(`  Total Passed: ${directPassed + cmpPassed}`);
console.log(`  Total Failed: ${directFailed + cmpFailed}`);
console.log('='.repeat(80));

process.exit(directFailed + cmpFailed > 0 ? 1 : 0);
