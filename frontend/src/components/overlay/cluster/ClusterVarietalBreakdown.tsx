/**
 * frontend/src/components/overlay/cluster/ClusterVarietalBreakdown.tsx
 *
 * Grape Varietals Composition card for the Macro Cluster.
 * Visualizes the proportional varietal make-up using:
 * - Dominant variety spotlight
 * - Multi-segment proportional progress bar
 * - Detailed varietal rows with bottle count and percentage
 */

import React from 'react';
import type { VarietalStat } from '../../../utils/clusterAnalytics';
import { Wine, Award } from 'lucide-react';

interface ClusterVarietalBreakdownProps {
  varieties: VarietalStat[];
  dominantVariety?: string;
  accentColor: string;
}

export const ClusterVarietalBreakdown: React.FC<ClusterVarietalBreakdownProps> = ({
  varieties,
  dominantVariety,
  accentColor,
}) => {
  if (!varieties || varieties.length === 0) return null;

  // Varietal palette starting with cluster accentColor for the dominant variety
  const varietalPalette = [
    accentColor,
    '#e5c158',
    '#b83344',
    '#8e44ad',
    '#27ae60',
    '#e67e22',
    '#607d8b',
  ];

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#e5c158]">
          <Wine className="h-3.5 w-3.5 text-[#e5c158]" />
          <span>Grape Varieties Composition</span>
        </h4>
        {dominantVariety && (
          <span className="flex items-center gap-1 text-[10px] text-[#fdf0d5] bg-white/5 border border-white/10 px-2 py-0.5 rounded-full">
            <Award className="h-3 w-3 text-[#e5c158]" />
            <span>Lead: {dominantVariety}</span>
          </span>
        )}
      </div>

      {/* Proportional Segmented Progress Bar */}
      <div className="h-3 w-full overflow-hidden rounded-full bg-[#160f1d] p-0.5 border border-white/10 flex">
        {varieties.map((v, i) => {
          const color = varietalPalette[i % varietalPalette.length];
          const pct = Math.max(v.percentage, 1); // ensure at least 1% visible width if present
          return (
            <div
              key={v.name}
              style={{
                width: `${pct}%`,
                backgroundColor: color,
              }}
              title={`${v.name}: ${v.count.toLocaleString()} wines (${v.percentage}%)`}
              className="h-full transition-all duration-300 first:rounded-l-full last:rounded-r-full hover:brightness-125"
            />
          );
        })}
      </div>

      {/* Varietal Legend & Breakdown List */}
      <div className="grid grid-cols-2 gap-2 pt-1 text-xs">
        {varieties.map((v, i) => {
          const color = varietalPalette[i % varietalPalette.length];
          return (
            <div
              key={v.name}
              className="flex items-center justify-between rounded-lg border border-white/5 bg-[#140d1a]/80 px-2.5 py-1.5 backdrop-blur-sm"
            >
              <div className="flex items-center gap-2 min-w-0 pr-1">
                <span
                  className="h-2 w-2 rounded-full flex-shrink-0"
                  style={{ backgroundColor: color }}
                />
                <span className="truncate text-[11px] font-medium text-[#fdf0d5]" title={v.name}>
                  {v.name}
                </span>
              </div>
              <div className="flex items-center gap-1.5 flex-shrink-0">
                <span className="text-[10px] text-[#a69aa8]">{v.count.toLocaleString()}</span>
                <span className="rounded bg-white/5 px-1 py-0.5 text-[9.5px] font-semibold text-[#e5c158]">
                  {v.percentage}%
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
