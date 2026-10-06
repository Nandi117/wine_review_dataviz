// Test script for Generalized Fibonacci Conical Spiral layout math
import fs from 'fs';

export const DEFAULT_CONICAL_CONFIG = {
  height: 200.0,
  radiusTop: 85.0,
  radiusBottom: 12.0,
  gamma: 0.85,
  goldenAngleDeg: 137.5077,
  clusterRadius: 24.0,
};

const DEG_TO_RAD = Math.PI / 180.0;

export function computeClusterCenters(k, config = {}) {
  const cfg = { ...DEFAULT_CONICAL_CONFIG, ...config };
  const centers = [];
  const deltaR = cfg.radiusTop - cfg.radiusBottom;

  for (let c = 0; c < k; c++) {
    const t = (c + 0.5) / k;
    const y = -cfg.height / 2.0 + t * cfg.height;
    const coneRadius = cfg.radiusBottom + Math.pow(t, cfg.gamma) * deltaR;
    const thetaRad = c * cfg.goldenAngleDeg * DEG_TO_RAD;
    const x = coneRadius * Math.cos(thetaRad);
    const z = coneRadius * Math.sin(thetaRad);

    centers.push({
      id: c,
      x,
      y,
      z,
      t,
      coneRadius,
      thetaRad,
      radius: cfg.clusterRadius,
    });
  }

  return centers;
}

export function computeClusterCentersFlat(k, config = {}) {
  const cfg = { ...DEFAULT_CONICAL_CONFIG, ...config };
  const flat = new Float32Array(k * 3);
  const deltaR = cfg.radiusTop - cfg.radiusBottom;

  for (let c = 0; c < k; c++) {
    const t = (c + 0.5) / k;
    const y = -cfg.height / 2.0 + t * cfg.height;
    const coneRadius = cfg.radiusBottom + Math.pow(t, cfg.gamma) * deltaR;
    const thetaRad = c * cfg.goldenAngleDeg * DEG_TO_RAD;

    flat[c * 3 + 0] = coneRadius * Math.cos(thetaRad);
    flat[c * 3 + 1] = y;
    flat[c * 3 + 2] = coneRadius * Math.sin(thetaRad);
  }

  return flat;
}

export function computeWorldPositions(localPositions, clusterIds, clusterCentersFlat, clusterRadius = 24.0) {
  const n = clusterIds.length;
  if (localPositions.length < n * 3) {
    throw new Error(`localPositions length ${localPositions.length} is less than required ${n * 3}`);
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

export function computeInstanceMatrices(worldPositions, baseScale = 1.0) {
  const n = worldPositions.length / 3;
  const matrices = new Float32Array(n * 16);

  for (let i = 0; i < n; i++) {
    const i16 = i * 16;
    const i3 = i * 3;

    matrices[i16 + 0] = baseScale;
    matrices[i16 + 5] = baseScale;
    matrices[i16 + 10] = baseScale;

    matrices[i16 + 12] = worldPositions[i3 + 0];
    matrices[i16 + 13] = worldPositions[i3 + 1];
    matrices[i16 + 14] = worldPositions[i3 + 2];
    matrices[i16 + 15] = 1.0;
  }

  return matrices;
}

// Verification with actual binary data
const buf = fs.readFileSync('frontend/public/wine_data.bin');
const n = buf.readUInt32LE(8);
const k = buf.readUInt32LE(12);
const offPos = buf.readUInt32LE(24);
const offClusters = buf.readUInt32LE(36);

const localPos = new Float32Array(buf.buffer, buf.byteOffset + offPos, n * 3);
const clusterIds = new Uint16Array(buf.buffer, buf.byteOffset + offClusters, n);

console.log(`Loaded ${n} records, ${k} clusters.`);

const t0 = performance.now();
const centersFlat = computeClusterCentersFlat(k);
const worldPos = computeWorldPositions(localPos, clusterIds, centersFlat);
const matrices = computeInstanceMatrices(worldPos);
const t1 = performance.now();

console.log(`Computed all world positions & matrices in ${(t1 - t0).toFixed(2)} ms.`);
console.log(`World positions sample [0]: (${worldPos[0].toFixed(2)}, ${worldPos[1].toFixed(2)}, ${worldPos[2].toFixed(2)})`);
console.log(`Matrix sample [0] translation: (${matrices[12].toFixed(2)}, ${matrices[13].toFixed(2)}, ${matrices[14].toFixed(2)})`);

// Verify first cluster center
const centers = computeClusterCenters(k);
console.log('Cluster 0 center:', centers[0]);
console.log('Cluster 9 center:', centers[9]);
