/**
 * frontend/src/components/overlay/WineHoverTooltip.tsx
 *
 * Lightweight Docked Preview Badge for Hovered Wine Instances.
 * Displays quick feedback (title, winery, score, price, cluster) when hovering
 * a node in 3D WebGL without opening the full details drawer.
 */

import React from 'react';
import { Award, Wine } from 'lucide-react';
import type { WineDetail, ClusterMeta } from '../../types/wine';
import { SOMMELIER_PALETTE } from '../canvas/InstancedWines';
import { cn } from '../../lib/utils';

export interface WineHoverTooltipProps {
  wine: WineDetail | null;
  cluster: ClusterMeta | null;
  className?: string;
}

export const WineHoverTooltip: React.FC<WineHoverTooltipProps> = ({
  wine,
  cluster,
  className,
}) => {
  if (!wine) return null;

  const clusterColor =
    cluster !== null ? SOMMELIER_PALETTE[cluster.id % SOMMELIER_PALETTE.length] : '#e5c158';

  return (
    <div
      className={cn(
        'pointer-events-none fixed bottom-14 left-1/2 -translate-x-1/2 z-20 flex items-center gap-3 rounded-xl border border-white/15 bg-[#0f0a14]/90 px-4 py-2.5 shadow-2xl backdrop-blur-xl text-[#fdf0d5] select-none transition-all duration-150 animate-in fade-in zoom-in-95',
        className
      )}
    >
      <div
        className="flex h-7 w-7 items-center justify-center rounded-lg shadow-sm flex-shrink-0"
        style={{ backgroundColor: `${clusterColor}33`, borderColor: clusterColor, borderWidth: 1 }}
      >
        <Wine className="h-4 w-4" style={{ color: clusterColor }} />
      </div>

      <div className="max-w-xs truncate">
        <h4 className="text-xs font-semibold text-white truncate">{wine.title}</h4>
        <p className="text-[11px] text-[#c0b4c8] truncate">
          {wine.winery} • {wine.variety}
        </p>
      </div>

      <div className="flex items-center gap-2 pl-2 border-l border-white/10 flex-shrink-0">
        <span className="flex items-center gap-0.5 font-mono text-xs font-bold text-[#e5c158]">
          <Award className="h-3.5 w-3.5" />
          {wine.points}
        </span>
        <span className="font-mono text-xs font-semibold text-[#2e8b57]">
          ${wine.price.toFixed(0)}
        </span>
      </div>
    </div>
  );
};

export default WineHoverTooltip;
