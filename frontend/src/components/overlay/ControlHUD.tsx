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
  Sparkles,
  Layers,
  RotateCcw,
  Eye,
  GitBranch,
} from 'lucide-react';
import type { WineDataset, FilterState } from '../../types/wine';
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
  enableBloom: boolean;
  onToggleBloom: (enabled: boolean) => void;
  enableSpheres: boolean;
  onToggleSpheres: (enabled: boolean) => void;
  enableSplines: boolean;
  onToggleSplines: (enabled: boolean) => void;
  matchingCount?: number;
  className?: string;
}

export const ControlHUD: React.FC<ControlHUDProps> = ({
  dataset,
  filterState,
  onFilterChange,
  onResetFilters,
  colorMode,
  onColorModeChange,
  enableBloom,
  onToggleBloom,
  enableSpheres,
  onToggleSpheres,
  enableSplines,
  onToggleSplines,
  matchingCount,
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
    filterState.selectedRegionId !== null;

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
                <button
                  type="button"
                  onClick={() => onFilterChange({ selectedClusterId: null })}
                  className="text-[10px] text-[#c0b4c8] hover:text-white"
                >
                  All ({clusters.length})
                </button>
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
                    onClick={() =>
                      onFilterChange({
                        selectedClusterId: isSelected ? null : c.id,
                      })
                    }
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
                      {(c.title || c.name).replace(/\s*\([^)]*\)$/, '')}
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
            onSelectRegion={(regId) => onFilterChange({ selectedRegionId: regId })}
          />

          <div className="border-t border-white/5" />

          {/* 3D Visualization View Toggles */}
          <div className="space-y-2">
            <span className="flex items-center gap-1.5 text-xs font-medium text-[#e5c158]">
              <Eye className="h-3.5 w-3.5" />
              <span>3D Visual Modes</span>
            </span>

            {/* Color Mode Segmented Control */}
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

            {/* Feature Toggles: Bloom, Spheres, Splines */}
            <div className="grid grid-cols-3 gap-1.5 pt-1 text-[10px]">
              <button
                type="button"
                onClick={() => onToggleBloom(!enableBloom)}
                className={cn(
                  'flex flex-col items-center gap-1 rounded-lg p-2 transition border',
                  enableBloom
                    ? 'border-[#e5c158]/50 bg-[#251833] text-[#fdf0d5]'
                    : 'border-white/5 bg-[#160f1d] text-[#87788e]'
                )}
              >
                <Sparkles
                  className={cn('h-3.5 w-3.5', enableBloom ? 'text-[#e5c158]' : 'text-gray-500')}
                />
                <span>Bloom 92+</span>
              </button>

              <button
                type="button"
                onClick={() => onToggleSpheres(!enableSpheres)}
                className={cn(
                  'flex flex-col items-center gap-1 rounded-lg p-2 transition border',
                  enableSpheres
                    ? 'border-[#e5c158]/50 bg-[#251833] text-[#fdf0d5]'
                    : 'border-white/5 bg-[#160f1d] text-[#87788e]'
                )}
              >
                <Layers
                  className={cn('h-3.5 w-3.5', enableSpheres ? 'text-[#e5c158]' : 'text-gray-500')}
                />
                <span>Spheres</span>
              </button>

              <button
                type="button"
                onClick={() => onToggleSplines(!enableSplines)}
                className={cn(
                  'flex flex-col items-center gap-1 rounded-lg p-2 transition border',
                  enableSplines
                    ? 'border-[#e5c158]/50 bg-[#251833] text-[#fdf0d5]'
                    : 'border-white/5 bg-[#160f1d] text-[#87788e]'
                )}
              >
                <GitBranch
                  className={cn('h-3.5 w-3.5', enableSplines ? 'text-[#e5c158]' : 'text-gray-500')}
                />
                <span>3D Splines</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ControlHUD;
