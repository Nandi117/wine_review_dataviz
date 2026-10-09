/**
 * frontend/src/components/overlay/cluster/ClusterDistributionCharts.tsx
 *
 * Price & Points Quality Tier Distribution breakdown.
 * Displays dual distribution charts with sommelier tier badges,
 * percentage bars, and wine population counts.
 */

import React from 'react';
import type { TierStat } from '../../../utils/clusterAnalytics';
import { DollarSign, Award } from 'lucide-react';

interface ClusterDistributionChartsProps {
  priceTiers: TierStat[];
  scoreTiers: TierStat[];
  avgPrice?: number;
  medianPrice?: number;
  avgPoints?: number;
  medianPoints?: number;
  accentColor: string;
}

export const ClusterDistributionCharts: React.FC<ClusterDistributionChartsProps> = ({
  priceTiers,
  scoreTiers,
  avgPrice,
  medianPrice,
  avgPoints,
  medianPoints,
  accentColor,
}) => {
  return (
    <div className="space-y-4">
      {/* 1. Score / Quality Tier Distribution */}
      <div className="space-y-2.5">
        <div className="flex items-center justify-between">
          <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#e5c158]">
            <Award className="h-3.5 w-3.5 text-[#e5c158]" />
            <span>Score Quality Tiers</span>
          </h4>
          <div className="flex items-center gap-2 text-[10px] text-[#a69aa8]">
            {avgPoints && <span>Avg: <strong className="text-[#fdf0d5]">{avgPoints.toFixed(1)}</strong></span>}
            {medianPoints && <span>Med: <strong className="text-[#fdf0d5]">{medianPoints.toFixed(0)}</strong></span>}
          </div>
        </div>

        <div className="space-y-1.5 rounded-xl border border-white/5 bg-[#140d1a]/80 p-2.5 backdrop-blur-md">
          {scoreTiers.map((tier) => (
            <div key={tier.label} className="space-y-1">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-medium text-[#fdf0d5]">
                  {tier.label}{' '}
                  <span className="text-[10px] text-[#a69aa8]">({tier.sublabel})</span>
                </span>
                <span className="text-[10px] text-[#c0b4c8] font-mono">
                  {tier.count.toLocaleString()} ({tier.percentage}%)
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/5">
                <div
                  className="h-full rounded-full transition-all duration-500"
                  style={{
                    width: `${tier.percentage}%`,
                    backgroundColor: accentColor,
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 2. Bottle Price Tier Distribution */}
      <div className="space-y-2.5">
        <div className="flex items-center justify-between">
          <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#e5c158]">
            <DollarSign className="h-3.5 w-3.5 text-[#e5c158]" />
            <span>Bottle Price Tiers</span>
          </h4>
          <div className="flex items-center gap-2 text-[10px] text-[#a69aa8]">
            {avgPrice && <span>Avg: <strong className="text-[#fdf0d5]">${avgPrice.toFixed(0)}</strong></span>}
            {medianPrice && <span>Med: <strong className="text-[#fdf0d5]">${medianPrice.toFixed(0)}</strong></span>}
          </div>
        </div>

        <div className="space-y-1.5 rounded-xl border border-white/5 bg-[#140d1a]/80 p-2.5 backdrop-blur-md">
          {priceTiers.map((tier) => (
            <div key={tier.label} className="space-y-1">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-medium text-[#fdf0d5]">
                  {tier.label}{' '}
                  <span className="text-[10px] text-[#a69aa8]">({tier.sublabel})</span>
                </span>
                <span className="text-[10px] text-[#c0b4c8] font-mono">
                  {tier.count.toLocaleString()} ({tier.percentage}%)
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/5">
                <div
                  className="h-full rounded-full bg-[#d4af37] transition-all duration-500"
                  style={{
                    width: `${tier.percentage}%`,
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
