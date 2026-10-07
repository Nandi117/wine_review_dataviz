/**
 * frontend/src/hooks/useWineData.ts
 *
 * React hook to manage Web Worker lifecycle and load the 130k wine dataset.
 * Provides real-time progress, status feedback, and zero-copy dataset state.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import type { LoaderStage, WineDataset, WorkerResponse } from '../types/wine';

export interface UseWineDataResult {
  dataset: WineDataset | null;
  loading: boolean;
  progress: number;
  stage: LoaderStage;
  statusMessage: string;
  error: string | null;
  reload: () => void;
}

export function useWineData(
  binUrl: string = '/wine_data.bin',
  metaUrl: string = '/wine_meta.json'
): UseWineDataResult {
  const [dataset, setDataset] = useState<WineDataset | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [progress, setProgress] = useState<number>(0);
  const [stage, setStage] = useState<LoaderStage>('IDLE');
  const [statusMessage, setStatusMessage] = useState<string>('Initializing loader...');
  const [error, setError] = useState<string | null>(null);

  const workerRef = useRef<Worker | null>(null);

  const load = useCallback(() => {
    // Terminate existing worker if present
    if (workerRef.current) {
      workerRef.current.terminate();
      workerRef.current = null;
    }

    setLoading(true);
    setProgress(0);
    setStage('FETCHING_BIN');
    setStatusMessage('Connecting to binary data stream...');
    setError(null);

    // Instantiate Web Worker via standard Vite ESM worker URL
    const worker = new Worker(
      new URL('../workers/binaryLoader.worker.ts', import.meta.url),
      { type: 'module' }
    );
    workerRef.current = worker;

    worker.onmessage = (event: MessageEvent<WorkerResponse>) => {
      const msg = event.data;
      if (!msg) return;

      switch (msg.type) {
        case 'PROGRESS':
          setProgress(msg.progress);
          setStage(msg.stage);
          setStatusMessage(msg.message);
          break;

        case 'COMPLETE':
          if (msg.meta && msg.meta.clusters) {
            const counts = new Map<string, number>();
            
            msg.meta.clusters.forEach((c: any) => {
              const base = (c.title || c.name || '').replace(/\s*\([^)]*\)$/, '').trim();
              counts.set(base, (counts.get(base) || 0) + 1);
            });
            
            msg.meta.clusters.forEach((c: any) => {
              const base = (c.title || c.name || '').replace(/\s*\([^)]*\)$/, '').trim();
              const total = counts.get(base) || 1;
              if (total > 1) {
                // Use distinct aromas to differentiate identical base names
                const stopWords = ['fruit', 'red', 'black', 'white', 'ripe', 'dark', 'wine', 'flavor', 'finish', 'aroma', 'cherry', 'citrus', 'acidity', 'tannins', 'nose', 'palate', 'drink', 'blend'];
                const distinctAromas = (c.aromas_top || [])
                  .filter((a: string) => !stopWords.includes(a.toLowerCase()))
                  .map((a: string) => a.charAt(0).toUpperCase() + a.slice(1))
                  .slice(0, 2);
                  
                const suffix = distinctAromas.length > 0 ? ` (${distinctAromas.join(' & ')})` : ` I`;
                c.title = `${base}${suffix}`;
                c.name = c.title;
              } else {
                c.title = base;
                c.name = base;
              }
            });
          }

          setDataset({
            header: msg.header,
            buffer: msg.buffer,
            positions: msg.positions,
            scores: msg.scores,
            prices: msg.prices,
            clusters: msg.clusters,
            clusterIds: msg.clusters,
            regions: msg.regions,
            regionIds: msg.regions,
            neighbors: msg.neighbors,
            meta: msg.meta,
            stats: msg.stats,
          });
          setProgress(1.0);
          setStage('READY');
          setStatusMessage('Dataset ready.');
          setLoading(false);
          break;

        case 'ERROR':
          setError(msg.error);
          setStage('ERROR');
          setStatusMessage(`Error: ${msg.error}`);
          setLoading(false);
          break;
      }
    };

    worker.onerror = (err) => {
      console.error('[useWineData] Worker runtime error:', err);
      setError(err.message || 'Worker thread execution error.');
      setStage('ERROR');
      setLoading(false);
    };

    // Request load
    worker.postMessage({
      type: 'LOAD_DATA',
      binUrl,
      metaUrl,
    });
  }, [binUrl, metaUrl]);

  useEffect(() => {
    load();
    return () => {
      if (workerRef.current) {
        workerRef.current.terminate();
        workerRef.current = null;
      }
    };
  }, [load]);

  return {
    dataset,
    loading,
    progress,
    stage,
    statusMessage,
    error,
    reload: load,
  };
}
