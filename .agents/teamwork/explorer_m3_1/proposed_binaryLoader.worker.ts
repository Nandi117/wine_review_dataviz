/**
 * frontend/src/workers/binaryLoader.worker.ts
 *
 * Dedicated Web Worker for asynchronous binary streaming and companion JSON ingestion.
 * Fulfills Milestone 3 Feature 11:
 * - High-speed parallel fetch of /wine_data.bin (~5.45 MB) and /wine_meta.json (~62.8 MB)
 * - Decodes and validates 64-byte little-endian binary header (magic, version, N, offsets)
 * - Instantiates zero-copy TypedArray views (positions, scores, prices, clusters, regions, neighbors)
 * - Offloads expensive JSON parsing from the main UI thread to prevent 60 FPS frame drops
 * - Executes zero-copy transfer of the ArrayBuffer back to the main thread via postMessage transfer list
 * - Dispatches granular progress updates and supports graceful cancellation via AbortController
 */

import type {
  BinaryHeader,
  DatasetStats,
  WineDataArrays,
  WineMetadata,
  WorkerRequest,
  WorkerResponse,
} from '../types/wine';
import {
  computeDatasetStats,
  createDatasetViews,
  parseBinaryHeader,
} from '../types/wine';

// Reference to worker global scope
declare const self: DedicatedWorkerGlobalScope;

let activeAbortController: AbortController | null = null;

/**
 * Dispatches a progress event to the main UI thread.
 */
function postProgress(
  stage:
    | 'IDLE'
    | 'FETCHING_BIN'
    | 'PARSING_BIN'
    | 'FETCHING_META'
    | 'PARSING_META'
    | 'READY'
    | 'ERROR',
  progress: number,
  message: string
): void {
  const payload: WorkerResponse = {
    type: 'PROGRESS',
    stage,
    progress: Math.min(1.0, Math.max(0.0, progress)),
    message,
  };
  self.postMessage(payload);
}

/**
 * Loads both the binary buffer and companion metadata, transferring the binary buffer
 * to the main thread upon completion.
 */
async function loadDataset(
  binUrl: string = '/wine_data.bin',
  metaUrl: string = '/wine_meta.json'
): Promise<void> {
  // Cancel any ongoing load operation
  if (activeAbortController) {
    activeAbortController.abort();
  }
  activeAbortController = new AbortController();
  const signal = activeAbortController.signal;

  try {
    postProgress('FETCHING_BIN', 0.05, 'Initiating parallel fetch for wine dataset...');

    // 1. Initiate concurrent HTTP fetches for both assets
    const binFetchPromise = fetch(binUrl, { signal }).then(async (res) => {
      if (!res.ok) {
        throw new Error(`HTTP ${res.status} (${res.statusText}) while fetching binary from ${binUrl}`);
      }
      return res.arrayBuffer();
    });

    const metaFetchPromise = fetch(metaUrl, { signal }).then(async (res) => {
      if (!res.ok) {
        throw new Error(`HTTP ${res.status} (${res.statusText}) while fetching metadata from ${metaUrl}`);
      }
      // Stream and parse JSON in worker thread to prevent main thread frame jank
      return res.json() as Promise<WineMetadata>;
    });

    // 2. Await binary buffer download
    postProgress('FETCHING_BIN', 0.25, 'Downloading 4-byte aligned binary payload (5.45 MB)...');
    const buffer = await binFetchPromise;

    // 3. Parse header and validate byte alignment
    postProgress('PARSING_BIN', 0.5, 'Validating 64-byte header contract and typed arrays...');
    const header: BinaryHeader = parseBinaryHeader(buffer);

    // 4. Instantiate TypedArray views over buffer
    const views: WineDataArrays = createDatasetViews(buffer, header);

    // 5. Compute dataset summary statistics on the worker thread
    const precomputedStats: DatasetStats = computeDatasetStats(
      views.scores,
      views.prices,
      header.clusterCount,
      0 // Updated once metadata resolves
    );

    // Optional progressive dispatch: emit BINARY_READY if consumer desires early 3D mounting
    // Note: We do NOT transfer buffer here if we want to include it in the COMPLETE message,
    // or consumer can listen for COMPLETE.

    // 6. Await companion JSON metadata
    postProgress('FETCHING_META', 0.7, 'Downloading companion metadata JSON (clusters, regions, tasting notes)...');
    const meta: WineMetadata = await metaFetchPromise;

    postProgress('PARSING_META', 0.9, 'Verifying metadata cross-references...');

    // Cross-validate binary header record count against metadata
    if (meta.record_count !== header.recordCount) {
      console.warn(
        `[binaryLoader.worker] Record count mismatch between binary (${header.recordCount}) and metadata (${meta.record_count}).`
      );
    }
    if (meta.cluster_count !== header.clusterCount) {
      console.warn(
        `[binaryLoader.worker] Cluster count mismatch between binary (${header.clusterCount}) and metadata (${meta.cluster_count}).`
      );
    }

    // Finalize stats with total region count
    const stats: DatasetStats = {
      ...precomputedStats,
      regionCount: meta.regions.length,
    };

    postProgress('READY', 1.0, 'Dataset successfully parsed and verified.');

    // 7. Zero-copy Transferable ArrayBuffer transfer back to main thread
    const completionPayload: WorkerResponse = {
      type: 'COMPLETE',
      header,
      buffer,
      positions: views.positions,
      scores: views.scores,
      prices: views.prices,
      clusters: views.clusters,
      regions: views.regions,
      neighbors: views.neighbors,
      meta,
      stats,
    };

    // The second argument `[buffer]` transfers ownership of the 5.7 MB ArrayBuffer
    // to the main thread with 0 memory duplication and 0 copy overhead.
    self.postMessage(completionPayload, [buffer]);
  } catch (err) {
    if (signal.aborted) {
      // Aborted gracefully, do not emit error
      return;
    }
    const errorMessage = err instanceof Error ? err.message : String(err);
    console.error('[binaryLoader.worker] Ingestion failed:', err);
    self.postMessage({
      type: 'ERROR',
      error: errorMessage,
    } satisfies WorkerResponse);
  } finally {
    activeAbortController = null;
  }
}

// ============================================================================
// Worker Event Listener
// ============================================================================

self.addEventListener('message', (event: MessageEvent<WorkerRequest>) => {
  const message = event.data;
  if (!message || typeof message !== 'object') return;

  switch (message.type) {
    case 'LOAD_DATA': {
      const binUrl = message.binUrl ?? '/wine_data.bin';
      const metaUrl = message.metaUrl ?? '/wine_meta.json';
      void loadDataset(binUrl, metaUrl);
      break;
    }

    case 'CANCEL': {
      if (activeAbortController) {
        activeAbortController.abort();
        activeAbortController = null;
      }
      postProgress('IDLE', 0.0, 'Operation cancelled by user.');
      break;
    }

    default:
      console.warn('[binaryLoader.worker] Unrecognized message type:', message);
  }
});
