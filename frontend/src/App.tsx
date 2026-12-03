import React, { useState, useMemo, useCallback, useEffect } from 'react';
import { useWineData } from './hooks/useWineData';
import { WineScene } from './components/canvas/WineScene';
import { ControlHUD } from './components/overlay/ControlHUD';
import { WineDetailsDrawer } from './components/overlay/WineDetailsDrawer';
import { ClusterDetailsDrawer } from './components/overlay/ClusterDetailsDrawer';
import { WineHoverTooltip } from './components/overlay/WineHoverTooltip';
import { DEFAULT_FILTER_STATE, type FilterState, type WineDetail, type LayoutMode } from './types/wine';
import { isInstanceVisible } from './math/conicalLayout';
import { Wine, Sparkles, AlertCircle, RefreshCw } from 'lucide-react';

export const App: React.FC = () => {
  const { dataset, loading, progress, stage, statusMessage, error, reload } = useWineData();

  // Interactive filter state synchronized with GPU vertex shader uniforms (Feature 18)
  const [filterState, setFilterState] = useState<FilterState>(DEFAULT_FILTER_STATE);

  // 3D Visualization toggle states
  const [colorMode, setColorMode] = useState<'cluster' | 'score' | 'price'>('cluster');
  const [layoutMode, setLayoutMode] = useState<LayoutMode>('bunch');
  const [transitionDuration, setTransitionDuration] = useState<number>(3.0);
  const [autoRotate, setAutoRotate] = useState(true);

  // Visual & Selection Fine-Tuning State (Crystal Glass Depth View default)
  const [cloudOpacity, setCloudOpacity] = useState<number>(0.65);
  const [glowThreshold, setGlowThreshold] = useState<number>(94.0);
  const [clickSensitivity, setClickSensitivity] = useState<number>(1.5);
  const [cloudDepthWrite, setCloudDepthWrite] = useState<boolean>(true);

  const handleToggleAutoRotate = useCallback((enabled?: boolean) => {
    setAutoRotate((prev) => (typeof enabled === 'boolean' ? enabled : !prev));
  }, []);

  const handleLayoutModeChange = useCallback((mode: LayoutMode) => {
    setLayoutMode(mode);
  }, []);

  // Selection and hover states
  const [hoveredWineId, setHoveredWineId] = useState<number | null>(null);
  const [selectedWineId, setSelectedWineId] = useState<number | null>(null);
  const [isClusterDrawerOpen, setIsClusterDrawerOpen] = useState<boolean>(false);

  // Camera focus request (only dispatched when selecting a cluster from the left controller HUD)
  const [cameraFocusRequest, setCameraFocusRequest] = useState<{ clusterId: number | null; timestamp: number } | null>(null);

  // Filter mutation handlers (used by 3D canvas and general filters: does NOT jump camera and does NOT open drawer)
  const handleFilterChange = useCallback((updates: Partial<FilterState>) => {
    setFilterState((prev) => ({ ...prev, ...updates }));
    if (updates.selectedClusterId !== undefined && updates.selectedClusterId === null) {
      setIsClusterDrawerOpen(false);
    }
  }, []);

  // Dedicated cluster selector for left HUD (focuses camera AND opens breakdown drawer)
  const handleHUDClusterSelect = useCallback((clusterId: number | null) => {
    handleFilterChange({ selectedClusterId: clusterId });
    setCameraFocusRequest({ clusterId, timestamp: Date.now() });
    if (clusterId !== null) {
      setAutoRotate(false);
      setIsClusterDrawerOpen(true);
      setSelectedWineId(null);
    } else {
      setIsClusterDrawerOpen(false);
    }
  }, [handleFilterChange]);

  const handleResetFilters = useCallback(() => {
    setFilterState(DEFAULT_FILTER_STATE);
    setCameraFocusRequest({ clusterId: null, timestamp: Date.now() });
    setIsClusterDrawerOpen(false);
  }, []);

  // Drill-down filtering callbacks for the ClusterDetailsDrawer
  const handleSelectAroma = useCallback((aroma: string) => {
    setFilterState((prev) => ({
      ...prev,
      selectedAroma: prev.selectedAroma?.toLowerCase() === aroma.toLowerCase() ? null : aroma,
    }));
  }, []);

  const handleSelectVariety = useCallback((variety: string) => {
    setFilterState((prev) => ({
      ...prev,
      selectedVariety: prev.selectedVariety?.toLowerCase() === variety.toLowerCase() ? null : variety,
    }));
  }, []);

  const handleSelectCountry = useCallback((country: string) => {
    setFilterState((prev) => ({
      ...prev,
      selectedCountry: prev.selectedCountry?.toLowerCase() === country.toLowerCase() ? null : country,
    }));
  }, []);

  // Region country lookup array for instant O(1) indexed check
  const regionCountryMap = useMemo(() => {
    if (!dataset?.meta?.regions) return [];
    const count = dataset.meta.regions.length;
    const map: string[] = new Array(count);
    for (let i = 0; i < count; i++) {
      const r = dataset.meta.regions[i];
      map[r.id] = r.country;
    }
    return map;
  }, [dataset]);

  // Compute active matching wine count across 130,000 instances (<0.5ms typed array traversal)
  const matchingCount = useMemo(() => {
    if (!dataset) return 0;
    const n = dataset.scores.length;
    const [minScore, maxScore] = filterState.scoreRange;
    const [minPrice, maxPrice] = filterState.priceRange;
    const cluster = filterState.selectedClusterId;
    const region = filterState.selectedRegionId;
    const country = filterState.selectedCountry;
    const variety = filterState.selectedVariety ? filterState.selectedVariety.toLowerCase() : null;
    const aroma = filterState.selectedAroma ? filterState.selectedAroma.toLowerCase() : null;
    const wines = dataset.meta?.wines;

    if (
      minScore <= 80 &&
      maxScore >= 100 &&
      minPrice <= 4 &&
      maxPrice >= 3300 &&
      cluster === null &&
      region === null &&
      country === null &&
      variety === null &&
      aroma === null
    ) {
      return n;
    }

    const scores = dataset.scores;
    const prices = dataset.prices;
    const clusterIds = dataset.clusterIds ?? dataset.clusters;
    const regionIds = dataset.regionIds ?? dataset.regions;

    let count = 0;
    for (let i = 0; i < n; i++) {
      const s = scores[i];
      if (s < minScore || s > maxScore) continue;
      const p = prices[i];
      if (p < minPrice || p > maxPrice) continue;
      if (cluster !== null && clusterIds[i] !== cluster) continue;
      const rId = regionIds[i];
      if (region !== null && rId !== region) continue;
      if (country !== null && country !== 'All' && regionCountryMap[rId] !== country) continue;
      if (variety && wines && wines[i]?.variety?.toLowerCase() !== variety) continue;
      if (aroma && wines) {
        const tags = wines[i]?.aroma_tags;
        if (!tags || !tags.some((t) => t.toLowerCase().includes(aroma) || aroma.includes(t.toLowerCase()))) continue;
      }
      count++;
    }
    return count;
  }, [dataset, filterState, regionCountryMap]);

  // Check if selected wine passes active filters
  const isSelectedWineInFilter = useMemo(() => {
    if (selectedWineId === null || !dataset) return false;
    const clusterIds = dataset.clusterIds ?? dataset.clusters;
    const regionIds = dataset.regionIds ?? dataset.regions;
    return isInstanceVisible(
      selectedWineId,
      dataset.scores,
      dataset.prices,
      clusterIds,
      regionIds,
      {
        scoreRange: filterState.scoreRange,
        priceRange: filterState.priceRange,
        selectedCluster: filterState.selectedClusterId,
        selectedRegion: filterState.selectedRegionId,
        selectedCountry: filterState.selectedCountry,
        selectedVariety: filterState.selectedVariety,
        selectedAroma: filterState.selectedAroma,
        regionCountryMap,
        wines: dataset.meta?.wines,
      }
    );
  }, [selectedWineId, dataset, filterState, regionCountryMap]);

  // If the currently selected wine is no longer in the active filter, automatically remove it
  useEffect(() => {
    if (selectedWineId !== null && !isSelectedWineInFilter) {
      setSelectedWineId(null);
    }
  }, [selectedWineId, isSelectedWineInFilter]);

  // Selected wine metadata record (only populated if wine passes active filter)
  const selectedWine = useMemo(() => {
    if (selectedWineId === null || !isSelectedWineInFilter || !dataset?.meta?.wines) return null;
    return dataset.meta.wines[selectedWineId] ?? null;
  }, [selectedWineId, isSelectedWineInFilter, dataset]);

  // Selected wine macro cluster metadata
  const selectedCluster = useMemo(() => {
    if (!selectedWine || !dataset?.meta?.clusters) return null;
    return dataset.meta.clusters[selectedWine.cluster_id] ?? null;
  }, [selectedWine, dataset]);

  // Active macro cluster metadata from filter selection
  const activeClusterMeta = useMemo(() => {
    if (filterState.selectedClusterId === null || !dataset?.meta?.clusters) return null;
    return dataset.meta.clusters[filterState.selectedClusterId] ?? null;
  }, [filterState.selectedClusterId, dataset]);

  // Selected wine geographic region metadata
  const selectedRegion = useMemo(() => {
    if (!selectedWine || !dataset?.meta?.regions) return null;
    return dataset.meta.regions[selectedWine.region_id] ?? null;
  }, [selectedWine, dataset]);

  // Precomputed top 5 sensory twin neighbors for the selected wine (Feature 19)
  const sensoryTwins = useMemo(() => {
    if (selectedWineId === null || !isSelectedWineInFilter || !dataset?.neighbors || !dataset?.meta?.wines) return [];
    const clusterIds = dataset.clusterIds ?? dataset.clusters;
    const regionIds = dataset.regionIds ?? dataset.regions;
    const filterCriteria = {
      scoreRange: filterState.scoreRange,
      priceRange: filterState.priceRange,
      selectedCluster: filterState.selectedClusterId,
      selectedRegion: filterState.selectedRegionId,
      selectedCountry: filterState.selectedCountry,
      selectedVariety: filterState.selectedVariety,
      selectedAroma: filterState.selectedAroma,
      regionCountryMap,
      wines: dataset.meta?.wines,
    };

    const k = dataset.header?.kNeighbors ?? 5;
    const base = selectedWineId * k;
    const twins: WineDetail[] = [];
    for (let i = 0; i < k; i++) {
      const twinIdx = dataset.neighbors[base + i];
      if (twinIdx !== undefined && twinIdx < dataset.meta.wines.length) {
        // Only include twins that match all active filters!
        const inFilter = isInstanceVisible(
          twinIdx,
          dataset.scores,
          dataset.prices,
          clusterIds,
          regionIds,
          filterCriteria
        );
        if (inFilter) {
          twins.push(dataset.meta.wines[twinIdx]);
        }
      }
    }
    return twins;
  }, [selectedWineId, isSelectedWineInFilter, dataset, filterState, regionCountryMap]);

  // Hovered wine preview metadata for lightweight hover tooltip
  const hoveredWine = useMemo(() => {
    if (hoveredWineId === null || selectedWineId !== null || !dataset?.meta?.wines) return null;
    const clusterIds = dataset.clusterIds ?? dataset.clusters;
    const regionIds = dataset.regionIds ?? dataset.regions;
    const inFilter = isInstanceVisible(
      hoveredWineId,
      dataset.scores,
      dataset.prices,
      clusterIds,
      regionIds,
      {
        scoreRange: filterState.scoreRange,
        priceRange: filterState.priceRange,
        selectedCluster: filterState.selectedClusterId,
        selectedRegion: filterState.selectedRegionId,
        selectedCountry: filterState.selectedCountry,
        selectedVariety: filterState.selectedVariety,
        selectedAroma: filterState.selectedAroma,
        regionCountryMap,
        wines: dataset.meta?.wines,
      }
    );
    if (!inFilter) return null;
    return dataset.meta.wines[hoveredWineId] ?? null;
  }, [hoveredWineId, selectedWineId, dataset, filterState, regionCountryMap]);

  const hoveredCluster = useMemo(() => {
    if (!hoveredWine || !dataset?.meta?.clusters) return null;
    return dataset.meta.clusters[hoveredWine.cluster_id] ?? null;
  }, [hoveredWine, dataset]);

  // Error screen if binary worker ingestion fails
  if (error) {
    return (
      <div className="flex h-screen w-screen flex-col items-center justify-center bg-[#0a070e] text-[#f5ebe0] px-4">
        <div className="max-w-md w-full rounded-2xl border border-red-900/60 bg-red-950/20 p-8 text-center backdrop-blur-xl shadow-2xl">
          <AlertCircle className="mx-auto mb-4 h-12 w-12 text-red-400" />
          <h2 className="text-xl font-semibold text-red-200">Data Ingestion Failed</h2>
          <p className="mt-2 text-sm text-red-300/80">{error}</p>
          <button
            onClick={reload}
            className="mt-6 inline-flex items-center gap-2 rounded-xl bg-red-700/80 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-red-600 focus:outline-none focus:ring-2 focus:ring-red-400"
          >
            <RefreshCw className="h-4 w-4" />
            Retry Ingestion
          </button>
        </div>
      </div>
    );
  }

  // Loading Screen while Web Worker loads and parses binary + JSON payload
  if (loading || !dataset) {
    const percent = Math.round(progress * 100);
    return (
      <div className="flex h-screen w-screen flex-col items-center justify-center bg-[#0a070e] text-[#f5ebe0] select-none">
        <div className="relative flex flex-col items-center max-w-md w-full px-6 text-center">
          {/* Glowing Animated Icon */}
          <div className="relative mb-6">
            <div className="absolute -inset-4 rounded-full bg-gradient-to-r from-[#8b1e3f] to-[#e5c158] opacity-30 blur-xl animate-pulse" />
            <div className="relative flex h-20 w-20 items-center justify-center rounded-2xl border border-[#e5c158]/30 bg-[#160f1d] shadow-2xl">
              <Wine className="h-10 w-10 text-[#e5c158] animate-bounce" />
            </div>
          </div>

          <h1 className="text-2xl font-bold tracking-tight text-[#fdf0d5] mb-1">
            Wine Review 3D WebGL
          </h1>
          <p className="text-xs uppercase tracking-widest text-[#d4a373] font-medium mb-6">
            130,000 Wines • Conical Spiral Manifold
          </p>

          {/* Progress Bar Container */}
          <div className="w-full bg-[#1c1424] rounded-full h-2.5 mb-3 border border-[#3b2a47] overflow-hidden shadow-inner">
            <div
              className="bg-gradient-to-r from-[#8b1e3f] via-[#c68b59] to-[#e5c158] h-full rounded-full transition-all duration-300 ease-out"
              style={{ width: `${percent}%` }}
            />
          </div>

          {/* Percentage & Status Feedback */}
          <div className="w-full flex justify-between items-center text-xs text-[#a394a8] mb-2 font-mono">
            <span>{stage}</span>
            <span className="font-semibold text-[#e5c158]">{percent}%</span>
          </div>

          <p className="text-xs text-[#c5b8cc] italic line-clamp-1 h-5">
            {statusMessage}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="relative h-screen w-screen overflow-hidden bg-[#0a070e]">
      {/* 3D Master WebGL Canvas Scene (Features 10, 13, 14, 15, 16, 18) */}
      <WineScene
        dataset={dataset}
        filterState={filterState}
        hoveredWineId={hoveredWineId}
        selectedWineId={selectedWineId}
        onHoverWine={setHoveredWineId}
        onSelectWine={setSelectedWineId}
        selectedClusterId={filterState.selectedClusterId}
        cameraFocusRequest={cameraFocusRequest}
        onSelectCluster={(cId) => handleFilterChange({ selectedClusterId: cId })}
        onCtrlClickCluster={handleHUDClusterSelect}
        colorMode={colorMode}
        enableBloom={true}
        enableSpheres={true}
        enableSplines={true}
        autoRotate={autoRotate}
        onAutoRotateChange={setAutoRotate}
        layoutMode={layoutMode}
        transitionDuration={transitionDuration}
        cloudOpacity={cloudOpacity}
        glowThreshold={glowThreshold}
        clickSensitivity={clickSensitivity}
        cloudDepthWrite={cloudDepthWrite}
      />

      {/* Floating Glassmorphic Sommelier Control HUD (Feature 17) */}
      <ControlHUD
        dataset={dataset}
        filterState={filterState}
        onFilterChange={handleFilterChange}
        onClusterSelect={handleHUDClusterSelect}
        onResetFilters={handleResetFilters}
        colorMode={colorMode}
        onColorModeChange={setColorMode}
        layoutMode={layoutMode}
        onLayoutModeChange={handleLayoutModeChange}
        transitionDuration={transitionDuration}
        onTransitionDurationChange={setTransitionDuration}
        autoRotate={autoRotate}
        onToggleAutoRotate={handleToggleAutoRotate}
        matchingCount={matchingCount}
        onOpenClusterDrawer={() => setIsClusterDrawerOpen(true)}
        isClusterDrawerOpen={isClusterDrawerOpen}
        cloudOpacity={cloudOpacity}
        onCloudOpacityChange={setCloudOpacity}
        glowThreshold={glowThreshold}
        onGlowThresholdChange={setGlowThreshold}
        clickSensitivity={clickSensitivity}
        onClickSensitivityChange={setClickSensitivity}
        cloudDepthWrite={cloudDepthWrite}
        onCloudDepthWriteChange={setCloudDepthWrite}
      />

      {/* Slide-out Macro Cluster Breakdown Drawer */}
      <ClusterDetailsDrawer
        isOpen={selectedWineId === null && isClusterDrawerOpen && activeClusterMeta !== null}
        onClose={() => setIsClusterDrawerOpen(false)}
        cluster={activeClusterMeta}
        dataset={dataset}
        selectedAroma={filterState.selectedAroma}
        onSelectAroma={handleSelectAroma}
        selectedVariety={filterState.selectedVariety}
        onSelectVariety={handleSelectVariety}
        selectedCountry={filterState.selectedCountry}
        onSelectCountry={handleSelectCountry}
      />

      {/* Slide-out Sensory Twin & Budget Dupe Drawer (Feature 19) */}
      <WineDetailsDrawer
        isOpen={selectedWineId !== null && isSelectedWineInFilter && selectedWine !== null}
        onClose={() => setSelectedWineId(null)}
        wine={selectedWine}
        cluster={selectedCluster ?? activeClusterMeta}
        region={selectedRegion}
        sensoryTwins={sensoryTwins}
        onSelectTwin={(twinId) => setSelectedWineId(twinId)}
        onHoverTwin={(twinId) => setHoveredWineId(twinId)}
        onBackToCluster={activeClusterMeta ? () => setSelectedWineId(null) : undefined}
      />

      {/* Lightweight Hover Preview Tooltip (when drawer is closed) */}
      {selectedWineId === null && hoveredWine && (
        <WineHoverTooltip
          wine={hoveredWine}
          cluster={hoveredCluster}
        />
      )}

      {/* Minimal Legend & Navigation Hint HUD */}
      <footer className="pointer-events-none absolute bottom-4 left-4 right-4 z-10 flex justify-between items-end text-xs text-[#a69aa8]">
        <div className="pointer-events-auto rounded-lg border border-white/5 bg-[#0f0a14]/70 px-3 py-1.5 backdrop-blur-md">
          <span className="flex items-center gap-2 text-[11px]">
            <Sparkles className="h-3.5 w-3.5 text-[#e5c158]" />
            Emissive Bloom: 92+ Point Benchmark Wines (22,276)
          </span>
        </div>

        <div className="pointer-events-auto rounded-lg border border-white/5 bg-[#0f0a14]/70 px-3 py-1.5 backdrop-blur-md text-[11px]">
          <span>Rotate: Drag • Zoom: Scroll • Pan: Right-Click • Click: Wine Details • Ctrl+Click: Cluster Breakdown</span>
        </div>
      </footer>
    </div>
  );
};

export default App;
