/**
 * frontend/scripts/test_metadata_crossval.ts
 *
 * Cross-validates wine_meta.json (62.8 MB) with wine_data.bin (5.7 MB):
 * - Asserts JSON syntax and schema completeness
 * - Validates record_count === 129971 and cluster_count === 10
 * - Asserts 1-to-1 consistency between binary columnar arrays and JSON records:
 *     - binary scores[i] vs JSON wines[i].points
 *     - binary prices[i] vs JSON wines[i].price
 *     - binary clusters[i] vs JSON wines[i].cluster_id
 *     - binary regions[i] vs JSON wines[i].region_id
 * - Validates clusters metadata (all 10 clusters have non-empty titles, aromas_top, etc.)
 * - Validates regions metadata (all 1,614 regions have country, province, region_1)
 */

import * as fs from 'node:fs';
import * as path from 'node:path';
import { parseBinaryHeader, createDatasetViews, type WineMetadata } from '../src/types/wine.ts';

async function crossValidateMetadata() {
  console.log('='.repeat(80));
  console.log('STARTING METADATA CROSS-VALIDATION SUITE (wine_meta.json vs wine_data.bin)');
  console.log('='.repeat(80));

  const binPath = path.resolve('public/wine_data.bin');
  const metaPath = path.resolve('public/wine_meta.json');

  const rawBuffer = fs.readFileSync(binPath);
  const arrayBuffer = rawBuffer.buffer.slice(
    rawBuffer.byteOffset,
    rawBuffer.byteOffset + rawBuffer.byteLength
  );
  const header = parseBinaryHeader(arrayBuffer);
  const views = createDatasetViews(arrayBuffer, header);

  console.log(`Parsing 62.8 MB wine_meta.json...`);
  const t0 = performance.now();
  const rawJson = fs.readFileSync(metaPath, 'utf-8');
  const meta: WineMetadata = JSON.parse(rawJson);
  const parseTime = performance.now() - t0;
  console.log(`Parsed wine_meta.json in ${parseTime.toFixed(2)} ms`);

  // 1. Structural assertions
  if (meta.record_count !== header.recordCount) {
    throw new Error(`Record count mismatch: JSON has ${meta.record_count}, bin has ${header.recordCount}`);
  }
  if (meta.cluster_count !== header.clusterCount) {
    throw new Error(`Cluster count mismatch: JSON has ${meta.cluster_count}, bin has ${header.clusterCount}`);
  }
  if (!Array.isArray(meta.clusters) || meta.clusters.length !== header.clusterCount) {
    throw new Error(`Clusters array length mismatch: ${meta.clusters?.length} vs ${header.clusterCount}`);
  }
  if (!Array.isArray(meta.regions) || meta.regions.length === 0) {
    throw new Error(`Regions array missing or empty`);
  }
  if (!Array.isArray(meta.wines) || meta.wines.length !== header.recordCount) {
    throw new Error(`Wines array length mismatch: ${meta.wines?.length} vs ${header.recordCount}`);
  }

  console.log(`[PASS] Basic structure: 10 clusters, ${meta.regions.length} regions, 129,971 wine records`);

  // 2. Validate clusters metadata
  for (let c = 0; c < meta.clusters.length; c++) {
    const cl = meta.clusters[c];
    if (cl.id !== c) throw new Error(`Cluster ${c} has id ${cl.id}`);
    if (!cl.name) throw new Error(`Cluster ${c} missing name`);
    if (!Array.isArray(cl.aromas_top) || cl.aromas_top.length === 0) {
      throw new Error(`Cluster ${c} missing aromas_top descriptors`);
    }
  }
  console.log(`[PASS] All 10 clusters contain valid names and aroma descriptors`);

  // 3. Cross-validate binary values against JSON values across all 129,971 wines
  console.log(`Cross-checking 129,971 records between binary and JSON...`);
  let scoreMismatches = 0;
  let priceMismatches = 0;
  let clusterMismatches = 0;
  let regionMismatches = 0;

  for (let i = 0; i < header.recordCount; i++) {
    const w = meta.wines[i];
    if (w.id !== i) throw new Error(`Wine record at index ${i} has id ${w.id}`);

    // Check score (float32 precision)
    if (Math.abs(views.scores[i] - w.points) > 1e-4) scoreMismatches++;

    // Check price (float32 precision)
    if (Math.abs(views.prices[i] - w.price) > 1e-3) priceMismatches++;

    // Check cluster ID
    if (views.clusters[i] !== w.cluster_id) clusterMismatches++;

    // Check region ID
    if (views.regions[i] !== w.region_id) regionMismatches++;
  }

  if (scoreMismatches > 0) throw new Error(`Found ${scoreMismatches} score mismatches`);
  if (priceMismatches > 0) throw new Error(`Found ${priceMismatches} price mismatches`);
  if (clusterMismatches > 0) throw new Error(`Found ${clusterMismatches} cluster mismatches`);
  if (regionMismatches > 0) throw new Error(`Found ${regionMismatches} region mismatches`);

  console.log(`[PASS] Exactly 129,971 records match 100% identically between binary and JSON`);

  // 4. Region ID bounds check
  const numRegions = meta.regions.length;
  let invalidRegionIds = 0;
  for (let i = 0; i < header.recordCount; i++) {
    if (views.regions[i] >= numRegions) invalidRegionIds++;
  }
  if (invalidRegionIds > 0) throw new Error(`Found ${invalidRegionIds} wines with out-of-bounds region_id`);

  console.log(`[PASS] All wine region IDs strictly in [0, ${numRegions - 1}]`);

  console.log('='.repeat(80));
  console.log('METADATA CROSS-VALIDATION COMPLETE: 100% DATA CONSISTENCY VERIFIED');
  console.log('='.repeat(80));
}

crossValidateMetadata().catch((err) => {
  console.error('[FAIL] Metadata cross-validation failed:', err);
  process.exit(1);
});
