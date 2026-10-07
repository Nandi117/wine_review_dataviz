/**
 * frontend/src/components/overlay/RegionSelector.tsx
 *
 * Searchable Geographic Region & Appellation Selector (Feature 17).
 * Filters across 1,614 geographic appellations with:
 * - Search input matching appellation, province, or country.
 * - Country quick-filter pills (US, France, Italy, Spain, etc.).
 * - Capped list rendering (top 50 matches) for high-performance 60 FPS responsiveness.
 * - Clear button and active selection display badge.
 */

import React, { useState, useMemo, useCallback } from 'react';
import { MapPin, Search, X, Check } from 'lucide-react';
import type { RegionMeta } from '../../types/wine';
import { cn } from '../../lib/utils';

export interface RegionSelectorProps {
  regions: readonly RegionMeta[];
  selectedRegionId: number | null;
  selectedCountry: string | null;
  onSelectRegion: (regionId: number | null, country?: string | null) => void;
  onSelectCountry: (country: string | null) => void;
  className?: string;
}

const TOP_COUNTRIES = [
  'All',
  'US',
  'France',
  'Italy',
  'Spain',
  'Portugal',
  'Chile',
  'Argentina',
  'Australia',
] as const;

export function formatRegionLabel(r: RegionMeta): string {
  if (r.region_1 && r.region_1 !== 'Unknown') {
    return `${r.region_1}, ${r.province} (${r.country})`;
  }
  return `${r.province}, ${r.country}`;
}

export const RegionSelector: React.FC<RegionSelectorProps> = ({
  regions,
  selectedRegionId,
  selectedCountry,
  onSelectRegion,
  onSelectCountry,
  className,
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [isOpen, setIsOpen] = useState(false);

  // Active country string (normalized)
  const activeCountry = selectedCountry && selectedCountry !== 'All' ? selectedCountry : null;

  // Active region metadata
  const selectedRegion = useMemo(() => {
    if (selectedRegionId === null || selectedRegionId === undefined) return null;
    return regions.find((r) => r.id === selectedRegionId) ?? null;
  }, [regions, selectedRegionId]);

  // Filtered list capped at 50 for smooth UI rendering
  const filteredRegions = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const hasCountryFilter = activeCountry !== null;

    const results: RegionMeta[] = [];
    for (let i = 0; i < regions.length; i++) {
      const r = regions[i];

      if (hasCountryFilter && r.country !== activeCountry) {
        continue;
      }

      if (q) {
        const matchesQuery =
          r.region_1?.toLowerCase().includes(q) ||
          r.province?.toLowerCase().includes(q) ||
          r.country?.toLowerCase().includes(q);

        if (!matchesQuery) continue;
      }

      results.push(r);
      if (results.length >= 50) break;
    }

    return results;
  }, [regions, searchQuery, activeCountry]);

  const handleSelectRegion = useCallback(
    (r: RegionMeta) => {
      onSelectRegion(r.id, r.country);
      setIsOpen(false);
    },
    [onSelectRegion]
  );

  const handleCountryClick = useCallback(
    (country: string) => {
      if (country === 'All') {
        onSelectCountry(null);
        onSelectRegion(null, null);
      } else {
        // Toggle off if already selected with all subregions
        if (activeCountry === country && selectedRegionId === null) {
          onSelectCountry(null);
          onSelectRegion(null, null);
        } else {
          // Select country and include all its subregions!
          onSelectCountry(country);
          onSelectRegion(null, country);
        }
      }
    },
    [activeCountry, selectedRegionId, onSelectCountry, onSelectRegion]
  );

  const handleClear = useCallback(() => {
    onSelectRegion(null, null);
    onSelectCountry(null);
  }, [onSelectRegion, onSelectCountry]);

  return (
    <div
      className={cn('relative space-y-2 text-xs text-[#fdf0d5]', className)}
      onPointerDown={(e) => e.stopPropagation()}
      onWheel={(e) => e.stopPropagation()}
    >
      {/* Header Label */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5 font-medium text-[#e5c158]">
          <MapPin className="h-4 w-4" />
          <span>Appellation / Region</span>
        </div>
        {(selectedRegion || activeCountry) && (
          <button
            type="button"
            onClick={handleClear}
            className="flex items-center gap-1 text-[10px] text-red-300 hover:text-red-200 transition"
          >
            <X className="h-3 w-3" />
            <span>Clear</span>
          </button>
        )}
      </div>

      {/* Selected Region or Selected Country Badge */}
      {selectedRegion ? (
        <div className="flex items-center justify-between rounded-lg border border-[#e5c158]/30 bg-[#1e1329] px-3 py-2 text-xs shadow-inner">
          <div className="truncate mr-2">
            <span className="font-semibold text-[#fdf0d5]">
              {selectedRegion.region_1 && selectedRegion.region_1 !== 'Unknown'
                ? selectedRegion.region_1
                : selectedRegion.province}
            </span>
            <span className="text-[11px] text-[#c0b4c8] block">
              {selectedRegion.province}, {selectedRegion.country}
            </span>
          </div>
          <button
            type="button"
            onClick={() => setIsOpen(!isOpen)}
            className="rounded bg-[#2e1d3e] px-2 py-1 text-[10px] text-[#e5c158] hover:bg-[#3d2752]"
          >
            Change
          </button>
        </div>
      ) : activeCountry ? (
        <div className="flex items-center justify-between rounded-lg border border-[#e5c158]/30 bg-[#1e1329] px-3 py-2 text-xs shadow-inner">
          <div className="truncate mr-2">
            <span className="font-semibold text-[#fdf0d5]">
              {activeCountry}
            </span>
            <span className="text-[11px] text-[#c0b4c8] block">
              All Appellations & Subregions ({activeCountry})
            </span>
          </div>
          <button
            type="button"
            onClick={() => setIsOpen(!isOpen)}
            className="rounded bg-[#2e1d3e] px-2 py-1 text-[10px] text-[#e5c158] hover:bg-[#3d2752]"
          >
            Change
          </button>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setIsOpen(!isOpen)}
          className="flex w-full items-center justify-between rounded-lg border border-white/10 bg-[#160f1d] px-3 py-2 text-left text-xs text-[#c0b4c8] hover:border-white/20 transition"
        >
          <span className="flex items-center gap-2">
            <Search className="h-3.5 w-3.5 text-[#a69aa8]" />
            Search 1,614 appellations...
          </span>
          <span className="text-[10px] text-[#e5c158]">Browse ▾</span>
        </button>
      )}

      {/* Dropdown Panel */}
      {isOpen && (
        <div className="mt-1 rounded-xl border border-white/15 bg-[#120b18]/95 p-3 shadow-2xl backdrop-blur-xl z-20 space-y-2.5">
          {/* Search Input */}
          <div className="relative">
            <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#a69aa8]" />
            <input
              type="text"
              placeholder="Filter by appellation, province, country..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full rounded-lg border border-white/10 bg-[#1c1224] py-1.5 pl-8 pr-7 text-xs text-white placeholder-[#87788e] focus:border-[#e5c158] focus:outline-none"
              autoFocus
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                className="absolute right-2 top-2 text-gray-400 hover:text-white"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {/* Country Quick Filter Pills */}
          <div className="flex flex-wrap gap-1">
            {TOP_COUNTRIES.map((country) => {
              const isSelected =
                (country === 'All' && !activeCountry) ||
                (activeCountry === country);

              return (
                <button
                  key={country}
                  type="button"
                  onClick={() => handleCountryClick(country)}
                  className={cn(
                    'rounded px-1.5 py-0.5 text-[10px] transition',
                    isSelected
                      ? 'bg-[#e5c158] text-[#160f1d] font-semibold shadow-sm'
                      : 'bg-[#1e1329] text-[#c0b4c8] hover:bg-[#2b1b3b]'
                  )}
                >
                  {country}
                </button>
              );
            })}
          </div>

          {/* Region Results List */}
          <div className="max-h-48 overflow-y-auto space-y-1 pr-1">
            {filteredRegions.length === 0 ? (
              <div className="py-4 text-center text-xs text-[#87788e]">
                No matching appellations found
              </div>
            ) : (
              filteredRegions.map((r) => {
                const isSelected = selectedRegionId === r.id;
                return (
                  <button
                    key={r.id}
                    type="button"
                    onClick={() => handleSelectRegion(r)}
                    className={cn(
                      'flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-xs transition',
                      isSelected
                        ? 'bg-[#e5c158]/20 text-[#fdf0d5] font-semibold border border-[#e5c158]/40'
                        : 'hover:bg-[#201429] text-[#d6cbdb]'
                    )}
                  >
                    <span className="truncate pr-2">{formatRegionLabel(r)}</span>
                    {isSelected && <Check className="h-3.5 w-3.5 text-[#e5c158] flex-shrink-0" />}
                  </button>
                );
              })
            )}
          </div>

          {/* Close dropdown button */}
          <div className="flex justify-between items-center pt-1 border-t border-white/5 text-[10px] text-[#a69aa8]">
            <span>Showing up to {filteredRegions.length} matches</span>
            <button
              type="button"
              onClick={() => setIsOpen(false)}
              className="text-[#e5c158] hover:underline"
            >
              Close
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

export default RegionSelector;
