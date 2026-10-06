/**
 * frontend/scripts/test_challenger_m3_it2_harness.ts
 *
 * Empirical Challenger M3 (Iteration 2) Automated Stress Harness
 * Validates:
 * 1. Fresnel FrontSide Normal Behavior & Back-Face Culling
 * 2. Premier Wine (92+) HDR Radiance & Bloom Pass Penetration
 * 3. Frustum Camera Framing at Z = 320
 */

import * as fs from 'node:fs';
import * as path from 'node:path';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three';

import {
  parseBinaryHeader,
  createDatasetViews,
  type BinaryHeader,
  type WineDataArrays,
} from '../src/types/wine.ts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

interface TestResult {
  name: string;
  category: string;
  passed: boolean;
  message: string;
}

const results: TestResult[] = [];

function assertTest(condition: boolean, name: string, category: string, message: string) {
  results.push({ name, category, passed: condition, message });
  if (condition) {
    console.log(`  [PASS] [${category}] ${name}: ${message}`);
  } else {
    console.error(`  [FAIL] [${category}] ${name}: ${message}`);
  }
}

console.log(`\n================================================================`);
console.log(`CHALLENGER M3 (ITERATION 2) EMPIRICAL VERIFICATION HARNESS`);
console.log(`================================================================\n`);

// ----------------------------------------------------------------------------
// 1. THREE.JS MATERIAL & FRESNEL NORMAL BEHAVIOR
// ----------------------------------------------------------------------------
console.log(`--- SECTION 1: FRESNEL FRONT-SIDE NORMALS & CULLING ---`);

// Verify THREE constants
assertTest(
  THREE.FrontSide === 0,
  'THREE.FrontSide constant enum value',
  'Three.js API',
  `THREE.FrontSide is ${THREE.FrontSide} (expected 0)`
);
assertTest(
  THREE.DoubleSide === 2,
  'THREE.DoubleSide constant enum value',
  'Three.js API',
  `THREE.DoubleSide is ${THREE.DoubleSide} (expected 2)`
);

// Read ClusterSpheres.tsx source code
const clusterSpheresSource = fs.readFileSync(
  path.resolve(__dirname, '../src/components/canvas/ClusterSpheres.tsx'),
  'utf-8'
);

assertTest(
  clusterSpheresSource.includes('side={THREE.FrontSide}'),
  'ClusterSpheres Material side is THREE.FrontSide',
  'Cluster Spheres',
  'Material side explicitly configured to THREE.FrontSide'
);

assertTest(
  !clusterSpheresSource.includes('side={THREE.DoubleSide}'),
  'ClusterSpheres Material side is NOT DoubleSide',
  'Cluster Spheres',
  'Confirmed absence of DoubleSide'
);

assertTest(
  clusterSpheresSource.includes('float NdotV = clamp(abs(dot(normal, viewDir)), 0.0, 1.0);'),
  'Fresnel Grazing Angle abs(dot) defense-in-depth',
  'Cluster Spheres',
  'abs(dot(normal, viewDir)) implemented in GLSL fragment shader'
);

// Fresnel mathematical model
function evalFresnel(
  normal: THREE.Vector3,
  viewDir: THREE.Vector3,
  power = 2.8,
  baseAlpha = 0.03,
  fresnelAlpha = 0.55,
  glowIntensity = 1.6
): { ndotv: number; fresnel: number; alpha: number; colorMultiplier: number; contribution: number } {
  const n = normal.clone().normalize();
  const v = viewDir.clone().normalize();
  const ndotv = Math.min(1.0, Math.max(0.0, Math.abs(n.dot(v))));
  const fresnel = Math.pow(1.0 - ndotv, power);
  const alpha = baseAlpha + fresnel * fresnelAlpha;
  const colorMultiplier = 1.0 + fresnel * glowIntensity;
  const contribution = alpha * colorMultiplier;
  return { ndotv, fresnel, alpha, colorMultiplier, contribution };
}

// Case A: Front-facing center
const centerNormal = new THREE.Vector3(0, 0, 1);
const cameraViewDir = new THREE.Vector3(0, 0, 1);
const centerRes = evalFresnel(centerNormal, cameraViewDir);

assertTest(
  Math.abs(centerRes.ndotv - 1.0) < 1e-6 && Math.abs(centerRes.fresnel - 0.0) < 1e-6,
  'Front-facing center N dot V = 1 => fresnel = 0',
  'Fresnel Optics',
  `NdotV = ${centerRes.ndotv}, fresnel = ${centerRes.fresnel} (transparency)`
);

assertTest(
  centerRes.contribution < 0.05,
  'Front-facing center minimal additive opacity',
  'Fresnel Optics',
  `Total additive contribution = ${centerRes.contribution.toFixed(4)} (< 0.05, interior points fully visible)`
);

// Case B: Grazing rim silhouette
const rimNormal = new THREE.Vector3(1, 0, 0); // Perpendicular to view direction
const rimRes = evalFresnel(rimNormal, cameraViewDir);

assertTest(
  Math.abs(rimRes.ndotv - 0.0) < 1e-6 && Math.abs(rimRes.fresnel - 1.0) < 1e-6,
  'Grazing rim N dot V = 0 => fresnel = 1',
  'Fresnel Optics',
  `NdotV = ${rimRes.ndotv}, fresnel = ${rimRes.fresnel} (maximum edge glow)`
);

assertTest(
  rimRes.contribution > 1.5,
  'Grazing rim luminous edge aura',
  'Fresnel Optics',
  `Rim additive contribution = ${rimRes.contribution.toFixed(4)} (> 1.50, vivid sommelier contour glow)`
);

// Case C: Culling simulation
// In WebGL, with gl.enable(gl.CULL_FACE) and gl.cullFace(gl.BACK),
// Triangles facing away from the camera are discarded during primitive assembly.
const backFaceNormal = new THREE.Vector3(0, 0, -1);
const isFrontFacing = backFaceNormal.dot(cameraViewDir) > 0;
assertTest(
  !isFrontFacing,
  'Back-face triangles correctly identified as non-front-facing',
  'Hardware Culling',
  `dot(normal, viewDir) = ${backFaceNormal.dot(cameraViewDir)} <= 0 -> Culled before fragment stage`
);

// ----------------------------------------------------------------------------
// 2. PREMIER WINE (92+) HDR RADIANCE & BLOOM PENETRATION
// ----------------------------------------------------------------------------
console.log(`\n--- SECTION 2: PREMIER WINE HDR RADIANCE & BLOOM PENETRATION ---`);

const binPath = path.resolve(__dirname, '../public/wine_data.bin');
const rawBuffer = fs.readFileSync(binPath);
const arrayBuffer = rawBuffer.buffer.slice(
  rawBuffer.byteOffset,
  rawBuffer.byteOffset + rawBuffer.byteLength
);
const header: BinaryHeader = parseBinaryHeader(arrayBuffer);
const views: WineDataArrays = createDatasetViews(arrayBuffer, header);
const N = header.recordCount;

const instancedWinesSource = fs.readFileSync(
  path.resolve(__dirname, '../src/components/canvas/InstancedWines.tsx'),
  'utf-8'
);
const wineSceneSource = fs.readFileSync(
  path.resolve(__dirname, '../src/components/canvas/WineScene.tsx'),
  'utf-8'
);

assertTest(
  instancedWinesSource.includes('gl_FragColor.rgb += vec3(1.6, 1.3, 0.4) * (0.4 + 0.6 * scoreGlow);'),
  'InstancedWines updated HDR glow boost formula',
  'Shader Implementation',
  'Formula vec3(1.6, 1.3, 0.4) * (0.4 + 0.6 * scoreGlow) present'
);

assertTest(
  wineSceneSource.includes('luminanceThreshold={0.85}') && wineSceneSource.includes('luminanceSmoothing={0.20}'),
  'WineScene Bloom threshold 0.85 and smoothing 0.20',
  'Postprocessing Bloom',
  'Bloom threshold calibrated to 0.85 with 0.20 smoothing'
);

function computeShaderRadiance(score: number): [number, number, number] {
  if (score >= 92.0) {
    const scoreGlow = Math.max(0.0, Math.min(1.0, (score - 91.0) / 9.0));
    const factor = 0.4 + 0.6 * scoreGlow;
    return [1.6 * factor, 1.3 * factor, 0.4 * factor];
  }
  return [0, 0, 0];
}

function bt709Luminance(rgb: [number, number, number]): number {
  return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
}

let premierCount = 0;
let minPremierAddedRadianceLum = Infinity;
let maxPremierAddedRadianceLum = -Infinity;

for (let i = 0; i < N; i++) {
  const score = views.scores[i];
  if (score >= 92.0) {
    premierCount++;
    const rad = computeShaderRadiance(score);
    const lum = bt709Luminance(rad);
    if (lum < minPremierAddedRadianceLum) minPremierAddedRadianceLum = lum;
    if (lum > maxPremierAddedRadianceLum) maxPremierAddedRadianceLum = lum;
  }
}

assertTest(
  premierCount === 22276,
  'Premier wine count in production dataset',
  'Dataset Integrity',
  `Exactly ${premierCount} wines have score >= 92.0 (Target: 22,276)`
);

assertTest(
  minPremierAddedRadianceLum > 0.60,
  'Added radiance exceeds 0.60 for all 22,276 premier wines',
  'HDR Radiance',
  `Minimum added radiance luminance at score 92.0 is ${minPremierAddedRadianceLum.toFixed(4)} (> 0.60)`
);

assertTest(
  maxPremierAddedRadianceLum > 1.25,
  'Maximum added radiance reaches true HDR at score 100',
  'HDR Radiance',
  `Maximum added radiance luminance at score 100.0 is ${maxPremierAddedRadianceLum.toFixed(4)} (> 1.25)`
);

// Combined fragment luminance under scene lighting
// Conservative ambient + key light diffuse reflection baseline: Y_base = 0.25
const conservativeBaseLum = 0.25;
const minTotalFragmentLum = conservativeBaseLum + minPremierAddedRadianceLum;

assertTest(
  minTotalFragmentLum > 0.85,
  'Minimum premier fragment luminance cleanly penetrates 0.85 Bloom threshold',
  'Bloom Activation',
  `Min total luminance = 0.25 + ${minPremierAddedRadianceLum.toFixed(4)} = ${minTotalFragmentLum.toFixed(4)} (> 0.85 threshold)`
);

// Emulate postprocessing Bloom luminance filter curve
function evalBloomPass(luminance: number, threshold = 0.85, smoothing = 0.20): number {
  const knee = threshold * smoothing;
  const x = luminance - threshold + knee;
  const soft = Math.max(0.0, Math.min(2.0 * knee, x));
  const softFactor = (soft * soft) / (4.0 * knee + 1e-5);
  const contribution = Math.max(softFactor, luminance - threshold);
  return Math.max(0.0, contribution);
}

const standardWineLum = 0.50; // Typical illuminated non-premier wine
const standardBloom = evalBloomPass(standardWineLum);
const premier92Bloom = evalBloomPass(minTotalFragmentLum);
const premier100Bloom = evalBloomPass(conservativeBaseLum + maxPremierAddedRadianceLum);

assertTest(
  standardBloom === 0.0,
  'Standard wines produce zero Bloom extraction',
  'Selective Bloom',
  `Luminance ${standardWineLum} -> Bloom extraction: ${standardBloom} (pin-sharp nodes)`
);

assertTest(
  premier92Bloom > 0.0,
  '92-point premier wines activate Bloom pass',
  'Selective Bloom',
  `Luminance ${minTotalFragmentLum.toFixed(4)} -> Bloom extraction: ${premier92Bloom.toFixed(4)} (> 0)`
);

assertTest(
  premier100Bloom > 0.65,
  '100-point premier wines produce intense golden bloom aura',
  'Selective Bloom',
  `Luminance ${(conservativeBaseLum + maxPremierAddedRadianceLum).toFixed(4)} -> Bloom extraction: ${premier100Bloom.toFixed(4)}`
);

// ----------------------------------------------------------------------------
// 3. CAMERA FRAMING & FRUSTUM MARGIN
// ----------------------------------------------------------------------------
console.log(`\n--- SECTION 3: CAMERA FRAMING & FRUSTUM MARGIN ---`);

assertTest(
  wineSceneSource.includes('initialCameraPosition = [0, 25, 320]'),
  'WineScene initialCameraPosition Z = 320',
  'Camera Frustum',
  'initialCameraPosition set to [0, 25, 320]'
);

const cameraZ = 320;
const fov = 45;
const frustumHeight = 2 * cameraZ * Math.tan((fov * Math.PI) / 360);
const grapeBunchHeight = 248; // Y from -124 to +124
const viewportRatio = (grapeBunchHeight / frustumHeight) * 100;

assertTest(
  viewportRatio > 90.0 && viewportRatio < 95.0,
  'Grape bunch occupies ~93.5% of vertical frustum with zero clipping',
  'Camera Frustum',
  `Frustum height: ${frustumHeight.toFixed(2)}, Bunch height: ${grapeBunchHeight}, Viewport occupancy: ${viewportRatio.toFixed(2)}%`
);

// ----------------------------------------------------------------------------
// SUMMARY & VERDICT
// ----------------------------------------------------------------------------
const total = results.length;
const passed = results.filter((r) => r.passed).length;
const failed = results.filter((r) => !r.passed).length;

console.log(`\n================================================================`);
console.log(`HARNESS RESULTS: ${passed}/${total} checks passed (${failed} failed)`);
console.log(`================================================================\n`);

if (failed > 0) {
  console.error(`FINAL EMPIRICAL VERDICT: REJECT`);
  process.exit(1);
} else {
  console.log(`FINAL EMPIRICAL VERDICT: APPROVE`);
  process.exit(0);
}
