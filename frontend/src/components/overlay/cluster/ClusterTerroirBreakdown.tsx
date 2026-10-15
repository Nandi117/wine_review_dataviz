/**
 * frontend/src/components/overlay/cluster/ClusterTerroirBreakdown.tsx
 *
 * Terroir & Geographic Distribution card for the Macro Cluster.
 * Highlights:
 * - Top producing countries with visual percentages (clickable to isolate in 3D)
 * - Key appellations / subregions characterizing this profile
 */

import React from 'react';
import type { GeographicStat } from '../../../utils/clusterAnalytics';
import { Globe, MapPin, X, Filter } from 'lucide-react';

interface ClusterTerroirBreakdownProps {
  topCountries: GeographicStat[];
  topAppellations: GeographicStat[];
  accentColor: string;
  selectedCountry?: string | null;
  onSelectCountry?: (country: string) => void;
}

export const ClusterTerroirBreakdown: React.FC<ClusterTerroirBreakdownProps> = ({
  topCountries,
  topAppellations,
  accentColor,
  selectedCountry,
  onSelectCountry,
}) => {
  if (!topCountries || topCountries.length === 0) return null;

  return (
    <div className="space-y-3.5">
      <div className="flex items-center justify-between">
        <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#e5c158]">
          <Globe className="h-3.5 w-3.5 text-[#e5c158]" />
          <span>Geographic Terroir</span>
        </h4>
        <span className="text-[10px] text-[#a69aa8]">Click country to isolate</span>
      </div>

      {/* Active country filter banner */}
      {selectedCountry && (
        <div className="flex items-center justify-between rounded-lg border border-[#e5c158]/30 bg-[#e5c158]/10 px-2.5 py-1 text-xs text-[#e5c158]">
          <div className="flex items-center gap-1.5">
            <Filter className="h-3 w-3" />
            <span>
              Isolating country: <strong>{selectedCountry}</strong>
            </span>
          </div>
          {onSelectCountry && (
            <button
              type="button"
              onClick={() => onSelectCountry(selectedCountry)}
              className="hover:text-white"
              title="Clear country filter"
            >
              <X className="h-3 w-3" />
            </button>
          )}
        </div>
      )}

      {/* Top Producing Countries */}
      <div className="space-y-1.5 rounded-xl border border-white/5 bg-[#140d1a]/80 p-2.5 backdrop-blur-md">
        <span className="text-[10.5px] font-medium text-[#c0b4c8] block mb-1">Leading Countries</span>
        <div className="space-y-1.5">
          {topCountries.map((c) => {
            const isSelected = selectedCountry?.toLowerCase() === c.name.toLowerCase();
            const isClickable = onSelectCountry !== undefined;

            return (
              <button
                type="button"
                key={c.name}
                disabled={!isClickable}
                onClick={() => isClickable && onSelectCountry(c.name)}
                className={`w-full text-left space-y-1 rounded-lg p-1.5 transition ${
                  isSelected
                    ? 'border border-[#e5c158] bg-[#e5c158]/20 ring-1 ring-[#e5c158]/50'
                    : isClickable
                    ? 'hover:bg-white/5 cursor-pointer'
                    : 'cursor-default'
                }`}
                title={isClickable ? `Click to isolate ${c.name} in 3D` : c.name}
              >
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-medium text-[#fdf0d5] flex items-center gap-1.5">
                    <span
                      className="h-1.5 w-1.5 rounded-full"
                      style={{ backgroundColor: accentColor }}
                    />
                    {c.name}
                    {isSelected && <X className="h-3 w-3 text-[#e5c158] ml-1" />}
                  </span>
                  <span className="text-[10px] text-[#c0b4c8] font-mono">
                    {c.count.toLocaleString()} ({c.percentage}%)
                  </span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/5">
                  <div
                    className="h-full rounded-full transition-all duration-500"
                    style={{
                      width: `${c.percentage}%`,
                      backgroundColor: accentColor,
                    }}
                  />
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Top Appellations / Subregions */}
      {topAppellations && topAppellations.length > 0 && (
        <div className="space-y-1.5">
          <span className="text-[10.5px] font-medium text-[#c0b4c8] flex items-center gap-1">
            <MapPin className="h-3 w-3 text-[#e5c158]" />
            <span>Notable Appellations & Regions</span>
          </span>
          <div className="grid grid-cols-2 gap-1.5">
            {topAppellations.map((app) => (
              <div
                key={app.name}
                className="flex flex-col rounded-lg border border-white/5 bg-[#140d1a]/80 p-2 backdrop-blur-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="truncate text-[11px] font-medium text-[#fdf0d5]" title={app.name}>
                    {app.name}
                  </span>
                  <span className="text-[9.5px] font-semibold text-[#e5c158]">
                    {app.percentage}%
                  </span>
                </div>
                {app.secondary && (
                  <span className="text-[9.5px] text-[#a69aa8] truncate">
                    {app.secondary} • {app.count.toLocaleString()} wines
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default ClusterTerroirBreakdown;
