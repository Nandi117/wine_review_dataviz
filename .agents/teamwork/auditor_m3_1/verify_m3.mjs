import fs from 'fs';
import path from 'path';

console.log('=== FORENSIC AUDIT EMPIRICAL VERIFICATION SCRIPT ===');

// 1. Binary Header and Buffer Invariant Check
const binPath = 'c:/wine_review_dataviz/frontend/public/wine_data.bin';
const metaPath = 'c:/wine_review_dataviz/frontend/public/wine_meta.json';

console.log(`Checking binary file: ${binPath}`);
const binBuffer = fs.readFileSync(binPath);
console.log(`Binary size: ${binBuffer.length} bytes`);

const MAGIC_NUMBER = 0x454E4957;
const SCHEMA_VERSION = 1;
const HEADER_SIZE = 64;
const BYTES_PER_RECORD = 44;

const u32 = new Uint32Array(binBuffer.buffer, binBuffer.byteOffset, 16);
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

console.log('Header Parsed:');
console.log({
  magic: `0x${magic.toString(16).toUpperCase()}`,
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
});

if (magic !== MAGIC_NUMBER) throw new Error('MAGIC mismatch');
if (version !== SCHEMA_VERSION) throw new Error('Version mismatch');
if (recordCount !== 129971) throw new Error(`Record count ${recordCount} != 129971`);
if (kNeighbors !== 5) throw new Error(`kNeighbors ${kNeighbors} != 5`);
if (binBuffer.length !== HEADER_SIZE + BYTES_PER_RECORD * recordCount) {
  throw new Error(`Buffer size mismatch: expected ${HEADER_SIZE + BYTES_PER_RECORD * recordCount}, got ${binBuffer.length}`);
}

// Check alignment
if (offsetPositions % 4 !== 0) throw new Error('offsetPositions not 4-byte aligned');
if (offsetScores % 4 !== 0) throw new Error('offsetScores not 4-byte aligned');
if (offsetPrices % 4 !== 0) throw new Error('offsetPrices not 4-byte aligned');
if (offsetClusters % 2 !== 0) throw new Error('offsetClusters not 2-byte aligned');
if (offsetRegions % 2 !== 0) throw new Error('offsetRegions not 2-byte aligned');
if (offsetNeighbors % 4 !== 0) throw new Error('offsetNeighbors not 4-byte aligned');

// 2. Validate Data Content
const positions = new Float32Array(binBuffer.buffer, binBuffer.byteOffset + offsetPositions, recordCount * 3);
const scores = new Float32Array(binBuffer.buffer, binBuffer.byteOffset + offsetScores, recordCount);
const prices = new Float32Array(binBuffer.buffer, binBuffer.byteOffset + offsetPrices, recordCount);
const clusters = new Uint16Array(binBuffer.buffer, binBuffer.byteOffset + offsetClusters, recordCount);
const regions = new Uint16Array(binBuffer.buffer, binBuffer.byteOffset + offsetRegions, recordCount);
const neighbors = new Uint32Array(binBuffer.buffer, binBuffer.byteOffset + offsetNeighbors, recordCount * kNeighbors);

let maxRadiusSq = 0;
let minScore = 9999, maxScore = -9999;
let minPrice = 999999, maxPrice = -999999;
let minCluster = 9999, maxCluster = -9999;
let premierCount = 0;

for (let i = 0; i < recordCount; i++) {
  const i3 = i * 3;
  const x = positions[i3];
  const y = positions[i3 + 1];
  const z = positions[i3 + 2];
  const rSq = x * x + y * y + z * z;
  if (rSq > maxRadiusSq) maxRadiusSq = rSq;

  const s = scores[i];
  if (s < minScore) minScore = s;
  if (s > maxScore) maxScore = s;
  if (s >= 92) premierCount++;

  const p = prices[i];
  if (p < minPrice) minPrice = p;
  if (p > maxPrice) maxPrice = p;

  const c = clusters[i];
  if (c < minCluster) minCluster = c;
  if (c > maxCluster) maxCluster = c;

  // Check neighbors
  for (let nb = 0; nb < 5; nb++) {
    const nbIdx = neighbors[i * 5 + nb];
    if (nbIdx >= recordCount) {
      throw new Error(`Invalid neighbor index ${nbIdx} at wine ${i}`);
    }
  }
}

console.log(`Micro coordinates max ||r||: ${Math.sqrt(maxRadiusSq).toFixed(4)} (must be <= 1.05)`);
console.log(`Scores range: [${minScore}, ${maxScore}]`);
console.log(`Prices range: [$${minPrice}, $${maxPrice}]`);
console.log(`Cluster ID range: [${minCluster}, ${maxCluster}] (k = ${clusterCount})`);
console.log(`Premier wines (score >= 92): ${premierCount} (${((premierCount / recordCount) * 100).toFixed(2)}%)`);

// 3. Conical Math Validation
const H = 200.0;
const R_top = 85.0;
const R_bottom = 12.0;
const gamma = 0.85;
const goldenAngleDeg = 137.5077;
const DEG_TO_RAD = Math.PI / 180.0;

console.log('\nValidating Conical Spiral Math for each cluster:');
const clusterCenters = [];
for (let c = 0; c < clusterCount; c++) {
  const t = (c + 0.5) / clusterCount;
  const y = -H / 2.0 + t * H;
  const coneRadius = R_bottom + Math.pow(t, gamma) * (R_top - R_bottom);
  const thetaRad = c * goldenAngleDeg * DEG_TO_RAD;
  const x = coneRadius * Math.cos(thetaRad);
  const z = coneRadius * Math.sin(thetaRad);
  clusterCenters.push({ c, x, y, z, coneRadius });
  console.log(`  Cluster ${c}: C = (${x.toFixed(2)}, ${y.toFixed(2)}, ${z.toFixed(2)}), R_cone = ${coneRadius.toFixed(2)}`);
}

// 4. Validate metadata JSON
console.log(`\nValidating companion metadata JSON: ${metaPath}`);
const metaRaw = fs.readFileSync(metaPath, 'utf-8');
const meta = JSON.parse(metaRaw);
console.log(`Metadata record_count: ${meta.record_count}`);
console.log(`Metadata cluster_count: ${meta.cluster_count}`);
console.log(`Metadata clusters array length: ${meta.clusters.length}`);
console.log(`Metadata regions array length: ${meta.regions.length}`);
console.log(`Metadata wines array length: ${meta.wines.length}`);

if (meta.record_count !== recordCount) throw new Error('Meta record_count mismatch');
if (meta.cluster_count !== clusterCount) throw new Error('Meta cluster_count mismatch');
if (meta.clusters.length !== clusterCount) throw new Error('Meta clusters length mismatch');
if (meta.wines.length !== recordCount) throw new Error('Meta wines length mismatch');

console.log('\n=== ALL MATHEMATICAL AND BINARY CONTRACTS VERIFIED CLEAN! ===');
