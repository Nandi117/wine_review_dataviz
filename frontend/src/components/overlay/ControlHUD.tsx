/**
 * frontend/src/components/overlay/ControlHUD.tsx
 *
 * Floating Sommelier Command Center & Glassmorphic Control HUD (Feature 17).
 * Hosts:
 * - Dataset metrics and real-time matching instance counter.
 * - 10 Macro Cluster selector pills mapped to authentic wine classifications.
 * - Embedded FilterSliders (score and non-linear price).
 * - Embedded RegionSelector (searchable 1,614 appellations).
 * - 3D View Toggles: Color Mode (Cluster/Score/Price), Emissive Bloom, Boundary Spheres, Bezier Splines.
 * - Collapsible card with minimizer for unobstructed 3D exploration.
 */

import React, { useState } from 'react';
import {
  Wine,
  ChevronDown,
  ChevronUp,
  Layers,
  RotateCcw,
  Eye,
  Play,
  Pause,
  Sparkles,
  Sliders,
  Cloud,
} from 'lucide-react';
import type { WineDataset, FilterState, LayoutMode } from '../../types/wine';
import { SOMMELIER_PALETTE } from '../canvas/InstancedWines';
import { FilterSliders } from './FilterSliders';
import { RegionSelector } from './RegionSelector';
import { cn } from '../../lib/utils';

export interface ControlHUDProps {
  dataset: WineDataset;
  filterState: FilterState;
  onFilterChange: (filters: Partial<FilterState>) => void;
  onResetFilters: () => void;
  colorMode: 'cluster' | 'score' | 'price';
  onColorModeChange: (mode: 'cluster' | 'score' | 'price') => void;
  layoutMode?: LayoutMode;
  onLayoutModeChange?: (mode: LayoutMode) => void;
  transitionDuration?: number;
  onTransitionDurationChange?: (duration: number) => void;
  autoRotate?: boolean;
  onToggleAutoRotate?: (enabled: boolean) => void;
  matchingCount?: number;
  onOpenClusterDrawer?: () => void;
  isClusterDrawerOpen?: boolean;
  onClusterSelect?: (clusterId: number | null) => void;
  cloudOpacity?: number;
  onCloudOpacityChange?: (opacity: number) => void;
  glowThreshold?: number;
  onGlowThresholdChange?: (threshold: number) => void;
  clickSensitivity?: number;
  onClickSensitivityChange?: (sensitivity: number) => void;
  cloudDepthWrite?: boolean;
  onCloudDepthWriteChange?: (depthWrite: boolean) => void;
  className?: string;
}

export const ControlHUD: React.FC<ControlHUDProps> = ({
  dataset,
  filterState,
  onFilterChange,
  onResetFilters,
  colorMode,
  onColorModeChange,
  layoutMode = 'bunch',
  onLayoutModeChange,
  transitionDuration = 3.0,
  onTransitionDurationChange,
  autoRotate = false,
  onToggleAutoRotate,
  matchingCount,
  onOpenClusterDrawer,
  isClusterDrawerOpen = false,
  onClusterSelect,
  cloudOpacity = 0.40,
  onCloudOpacityChange,
  glowThreshold = 94.0,
  onGlowThresholdChange,
  clickSensitivity = 1.5,
  onClickSensitivityChange,
  cloudDepthWrite = false,
  onCloudDepthWriteChange,
  className,
}) => {
  const [isExpanded, setIsExpanded] = useState(true);

  const totalCount = dataset.header.recordCount;
  const displayMatching = matchingCount !== undefined ? matchingCount : totalCount;
  const clusters = dataset.meta.clusters ?? [];

  // Check if filters are currently non-default
  const isFiltered =
    filterState.scoreRange[0] !== 80 ||
    filterState.scoreRange[1] !== 100 ||
    filterState.priceRange[0] !== 4 ||
    filterState.priceRange[1] < 3300 ||
    filterState.selectedClusterId !== null ||
    filterState.selectedRegionId !== null ||
    filterState.selectedCountry !== null;

  return (
    <div
      className={cn(
        'pointer-events-auto fixed top-4 left-4 z-20 w-84 sm:w-96 rounded-2xl border border-white/10 bg-[#0f0a14]/90 p-4 shadow-2xl backdrop-blur-xl text-[#fdf0d5] select-none transition-all duration-300',
        className
      )}
      onPointerDown={(e) => e.stopPropagation()}
      onWheel={(e) => e.stopPropagation()}
    >
      {/* 1. Header Bar: Title, Counts, and Collapse Toggle */}
      <div className="flex items-center justify-between pb-2 border-b border-white/10">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#e5c158]/30 bg-[#1e1329] text-[#e5c158] shadow-inner">
            <Wine className="h-4.5 w-4.5" />
          </div>
          <div>
            <h1 className="text-sm font-semibold tracking-wide text-white flex items-center gap-1.5">
              Sommelier 3D
              {isFiltered && (
                <span className="h-2 w-2 rounded-full bg-[#e5c158] animate-pulse" />
              )}
            </h1>
            <p className="text-[11px] text-[#a69aa8]">
              {displayMatching.toLocaleString()} / {totalCount.toLocaleString()} Wines
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          {isFiltered && (
            <button
              type="button"
              onClick={onResetFilters}
              title="Reset all filters"
              className="flex items-center gap-1 rounded-lg bg-[#1e1329] px-2 py-1 text-[10px] text-[#c0b4c8] hover:bg-[#2b1b3b] hover:text-white transition border border-white/5"
            >
              <RotateCcw className="h-3 w-3" />
              <span>Reset</span>
            </button>
          )}

          <button
            type="button"
            onClick={() => setIsExpanded(!isExpanded)}
            className="rounded-lg p-1 text-[#c0b4c8] hover:bg-white/10 hover:text-white transition"
            title={isExpanded ? 'Collapse Controls' : 'Expand Controls'}
          >
            {isExpanded ? (
              <ChevronUp className="h-4 w-4" />
            ) : (
              <ChevronDown className="h-4 w-4" />
            )}
          </button>
        </div>
      </div>

      {/* 2. Expandable Body */}
      {isExpanded && (
        <div className="mt-3.5 space-y-4 max-h-[calc(100vh-140px)] overflow-y-auto pr-1">
          {/* Macro Cluster Quick Selector */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs text-[#e5c158] font-medium">
              <span className="flex items-center gap-1.5">
                <Layers className="h-3.5 w-3.5" />
                <span>Macro Clusters (Fibonacci Spiral)</span>
              </span>
              {filterState.selectedClusterId !== null && (
                <div className="flex items-center gap-2">
                  {!isClusterDrawerOpen && onOpenClusterDrawer && (
                    <button
                      type="button"
                      onClick={onOpenClusterDrawer}
                      className="text-[10px] text-[#e5c158] hover:text-white underline underline-offset-2 transition"
                    >
                      View Breakdown
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      if (onClusterSelect) {
                        onClusterSelect(null);
                      } else {
                        onFilterChange({ selectedClusterId: null });
                      }
                    }}
                    className="text-[10px] text-[#c0b4c8] hover:text-white"
                  >
                    All ({clusters.length})
                  </button>
                </div>
              )}
            </div>

            <div className="grid grid-cols-2 gap-1 text-[11px]">
              {clusters.map((c) => {
                const isSelected = filterState.selectedClusterId === c.id;
                const paletteColor = SOMMELIER_PALETTE[c.id % SOMMELIER_PALETTE.length];

                return (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => {
                      if (isSelected) {
                        if (!isClusterDrawerOpen && onOpenClusterDrawer) {
                          onOpenClusterDrawer();
                        } else {
                          if (onClusterSelect) {
                            onClusterSelect(null);
                          } else {
                            onFilterChange({ selectedClusterId: null });
                          }
                        }
                      } else {
                        if (onClusterSelect) {
                          onClusterSelect(c.id);
                        } else {
                          onFilterChange({ selectedClusterId: c.id });
                        }
                      }
                    }}
                    className={cn(
                      'flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-left transition border',
                      isSelected
                        ? 'border-[#e5c158] bg-[#241733] text-white font-medium shadow-md'
                        : 'border-white/5 bg-[#160f1d]/80 text-[#c0b4c8] hover:bg-[#201529] hover:text-white'
                    )}
                  >
                    <span
                      className="h-2.5 w-2.5 rounded-full flex-shrink-0 shadow-sm"
                      style={{ backgroundColor: paletteColor }}
                    />
                    <span className="leading-tight">
                      {c.title || c.name}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="border-t border-white/5" />

          {/* Nested Filter Sliders (Score & Price) */}
          <FilterSliders
            scoreRange={filterState.scoreRange}
            priceRange={filterState.priceRange}
            onScoreChange={(range) => onFilterChange({ scoreRange: range })}
            onPriceChange={(range) => onFilterChange({ priceRange: range })}
          />

          <div className="border-t border-white/5" />

          {/* Nested Region Selector */}
          <RegionSelector
            regions={dataset.meta.regions ?? []}
            selectedRegionId={filterState.selectedRegionId}
            selectedCountry={filterState.selectedCountry}
            onSelectRegion={(regId, country) =>
              onFilterChange({
                selectedRegionId: regId,
                selectedCountry: country !== undefined ? country : filterState.selectedCountry,
              })
            }
            onSelectCountry={(country) =>
              onFilterChange({ selectedCountry: country, selectedRegionId: null })
            }
          />

          <div className="border-t border-white/5" />

          {/* 3D Visualization View Toggles */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-1.5 text-xs font-medium text-[#e5c158]">
                <Eye className="h-3.5 w-3.5" />
                <span>3D Visual Modes</span>
              </span>
              
              {onToggleAutoRotate && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onToggleAutoRotate(!autoRotate);
                  }}
                  onPointerDown={(e) => e.stopPropagation()}
                  title={autoRotate ? "Pause Auto-Rotation" : "Resume Auto-Rotation"}
                  className={cn(
                    "flex items-center gap-1 text-[10px] px-2.5 py-1 rounded-full border transition cursor-pointer select-none",
                    autoRotate 
                      ? "border-[#e5c158]/50 text-[#e5c158] bg-[#251833] hover:bg-[#2e1d40]" 
                      : "border-white/10 text-[#a69aa8] hover:text-white hover:bg-white/5"
                  )}
                >
                  {autoRotate ? <Pause className="h-2.5 w-2.5" /> : <Play className="h-2.5 w-2.5" />}
                  <span className="font-medium">{autoRotate ? "Rotating" : "Paused"}</span>
                </button>
              )}
            </div>

            {/* 3D Spatial Topology Layout Mode Switcher */}
            {onLayoutModeChange && (
              <div className="space-y-1">
                <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-[#a69aa8]">
                  <span>Spatial Topology</span>
                  <span className="text-[#e5c158] font-mono text-[9px]">
                    {layoutMode === 'bunch' ? 'Conical Cluster' : 'Manifold Galaxy'}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-1 rounded-lg bg-[#140c1b] p-1 border border-white/5 text-[11px]">
                  <button
                    type="button"
                    onClick={() => onLayoutModeChange('bunch')}
                    className={cn(
                      'flex items-center justify-center gap-1.5 rounded-md py-1.5 text-center font-medium transition',
                      layoutMode === 'bunch'
                        ? 'bg-[#e5c158] text-[#120b18] font-semibold shadow-sm'
                        : 'text-[#c0b4c8] hover:text-white hover:bg-white/5'
                    )}
                  >
                    <span>🍇</span>
                    <span>Grape Bunch</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => onLayoutModeChange('galaxy')}
                    className={cn(
                      'flex items-center justify-center gap-1.5 rounded-md py-1.5 text-center font-medium transition',
                      layoutMode === 'galaxy'
                        ? 'bg-gradient-to-r from-purple-500 to-indigo-500 text-white font-semibold shadow-sm'
                        : 'text-[#c0b4c8] hover:text-white hover:bg-white/5'
                    )}
                  >
                    <Sparkles className="h-3 w-3 text-purple-300" />
                    <span>Flavor Galaxy</span>
                  </button>
                </div>

                {/* Transition Speed / Duration Slider & Presets */}
                {onTransitionDurationChange && (
                  <div className="space-y-1.5 pt-2">
                    <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-[#a69aa8]">
                      <span>Transition Speed</span>
                      <span className="text-[#e5c158] font-mono text-[10px]">
                        {transitionDuration.toFixed(1)}s
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        type="range"
                        min={1.0}
                        max={6.0}
                        step={0.2}
                        value={transitionDuration}
                        onChange={(e) => onTransitionDurationChange(parseFloat(e.target.value))}
                        className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-[#251833] accent-[#e5c158]"
                      />
                    </div>
                    <div className="grid grid-cols-3 gap-1 text-[9px] text-[#a69aa8]">
                      <button
                        type="button"
                        onClick={() => onTransitionDurationChange(1.5)}
                        className={cn(
                          "py-0.5 rounded border border-white/5 hover:text-white text-center transition",
                          transitionDuration === 1.5 ? "bg-[#e5c158]/20 text-[#e5c158] border-[#e5c158]/40 font-semibold" : "bg-[#140c1b]"
                        )}
                      >
                        Fast (1.5s)
                      </button>
                      <button
                        type="button"
                        onClick={() => onTransitionDurationChange(3.0)}
                        className={cn(
                          "py-0.5 rounded border border-white/5 hover:text-white text-center transition",
                          transitionDuration === 3.0 ? "bg-[#e5c158]/20 text-[#e5c158] border-[#e5c158]/40 font-semibold" : "bg-[#140c1b]"
                        )}
                      >
                        Smooth (3.0s)
                      </button>
                      <button
                        type="button"
                        onClick={() => onTransitionDurationChange(4.5)}
                        className={cn(
                          "py-0.5 rounded border border-white/5 hover:text-white text-center transition",
                          transitionDuration === 4.5 ? "bg-[#e5c158]/20 text-[#e5c158] border-[#e5c158]/40 font-semibold" : "bg-[#140c1b]"
                        )}
                      >
                        Cinematic (4.5s)
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Color Mode Segmented Control */}
            <div className="space-y-1 pt-1">
              <div className="text-[10px] uppercase tracking-wider text-[#a69aa8]">
                Color Spectrum
              </div>
              <div className="grid grid-cols-3 gap-1 rounded-lg bg-[#140c1b] p-1 border border-white/5 text-[11px]">
              {(['cluster', 'score', 'price'] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => onColorModeChange(mode)}
                  className={cn(
                    'rounded-md py-1 text-center font-medium capitalize transition',
                    colorMode === mode
                      ? 'bg-[#e5c158] text-[#120b18] font-semibold shadow-sm'
                      : 'text-[#c0b4c8] hover:text-white'
                  )}
                >
                  {mode}
                </button>
              ))}
              </div>
            </div>

            <div className="border-t border-white/5" />

            {/* Cloud & Selection Fine-Tuning Panel */}
            <div className="space-y-2.5 rounded-xl bg-[#140c1b]/80 p-2.5 border border-white/5 shadow-inner">
              <div className="flex items-center justify-between text-[11px] font-semibold text-[#e5c158]">
                <span className="flex items-center gap-1.5">
                  <Sliders className="h-3.5 w-3.5" />
                  <span>Cloud & Selection Tuning</span>
                </span>
                <span className="text-[9px] uppercase tracking-wider text-[#a69aa8] font-mono">Live</span>
              </div>

              {/* 1. Nebula Cloud Opacity */}
              <div className="space-y-1">
                <div className="flex items-center justify-between text-[10px] text-[#c0b4c8]">
                  <span className="flex items-center gap-1">
                    <Cloud className="h-3 w-3 text-[#d4a373]" />
                    <span>Cloud Opacity (&lt; 94 pts)</span>
                  </span>
                  <span className="font-mono text-[#e5c158] font-medium">{Math.round(cloudOpacity * 100)}%</span>
                </div>
                <input
                  type="range"
                  min={0.10}
                  max={1.0}
                  step={0.05}
                  value={cloudOpacity}
                  onChange={(e) => onCloudOpacityChange?.(parseFloat(e.target.value))}
                  className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-[#251833] accent-[#e5c158]"
                />
                <div className="flex justify-between text-[8px] text-[#7d7185]">
                  <span>Translucent Nebula</span>
                  <span>Solid Opaque</span>
                </div>
              </div>

              {/* 2. Glow Score Threshold */}
              <div className="space-y-1 pt-1.5 border-t border-white/5">
                <div className="flex items-center justify-between text-[10px] text-[#c0b4c8]">
                  <span className="flex items-center gap-1">
                    <Sparkles className="h-3 w-3 text-[#e5c158]" />
                    <span>Glow Threshold</span>
                  </span>
                  <span className="font-mono text-[#e5c158] font-bold">{glowThreshold.toFixed(0)}+ pts</span>
                </div>
                <input
                  type="range"
                  min={90}
                  max={98}
                  step={1}
                  value={glowThreshold}
                  onChange={(e) => onGlowThresholdChange?.(parseFloat(e.target.value))}
                  className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-[#251833] accent-[#e5c158]"
                />
                <div className="flex justify-between text-[8px] text-[#7d7185]">
                  <span>90+ (Many)</span>
                  <span>94+ (Benchmark)</span>
                  <span>98+ (Cult)</span>
                </div>
              </div>

              {/* 3. Click & Hover Hit Sensitivity */}
              <div className="space-y-1 pt-1.5 border-t border-white/5">
                <div className="flex items-center justify-between text-[10px] text-[#c0b4c8]">
                  <span>Selection Snappiness</span>
                  <span className="font-mono text-[#e5c158] font-medium">{clickSensitivity.toFixed(1)}x</span>
                </div>
                <input
                  type="range"
                  min={0.8}
                  max={3.0}
                  step={0.2}
                  value={clickSensitivity}
                  onChange={(e) => onClickSensitivityChange?.(parseFloat(e.target.value))}
                  className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-[#251833] accent-[#e5c158]"
                />
                <div className="flex justify-between text-[8px] text-[#7d7185]">
                  <span>Pinpoint</span>
                  <span>Snappy (Magnetic)</span>
                  <span>Wide</span>
                </div>
              </div>

              {/* 4. Nebula Style Toggle */}
              <div className="pt-1.5 border-t border-white/5 flex items-center justify-between text-[10px]">
                <span className="text-[#c0b4c8]">Cloud Style</span>
                <button
                  type="button"
                  onClick={() => onCloudDepthWriteChange?.(!cloudDepthWrite)}
                  className="px-2 py-0.5 rounded border border-white/10 text-[9px] font-medium bg-[#1e1329] hover:bg-[#2b1b3b] text-[#e5c158] transition"
                >
                  {cloudDepthWrite ? 'Crystal (Depth)' : 'Nebula (Volumetric)'}
                </button>
              </div>
            </div>

          </div>
        </div>
      )}
    </div>
  );
};

export default ControlHUD;
