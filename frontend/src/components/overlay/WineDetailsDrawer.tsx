/**
 * frontend/src/components/overlay/WineDetailsDrawer.tsx
 *
 * Slide-out Sensory Twin & Budget Dupe Inspection Drawer (Feature 19).
 * Provides deep bidirectional 3D sommelier review inspection:
 * - Wine identity: Title, Winery, Grape Variety, Review Points, Bottle Price, Appellation.
 * - Sommelier tasting note quote & matched aroma lexicon wheel tags.
 * - Top 5 Nearest Sensory Twins:
 *   - Identifies and highlights "Budget Dupes" where twin points >= current points
 *     and twin price < current price, computing exact dollar savings.
 *   - Supports interactive clicking (onSelectTwin) to navigate between twins in 3D.
 *   - Supports hovering (onHoverTwin) to dynamically illuminate twin splines and nodes in WebGL.
 */

import React from 'react';
import {
  X,
  Wine,
  Award,
  MapPin,
  Tag,
  Sparkles,
  ArrowRight,
  TrendingDown,
  TrendingUp,
  ChevronLeft,
  Activity,
} from 'lucide-react';
import type { WineDetail, ClusterMeta, RegionMeta } from '../../types/wine';
import { getClusterAromaColor, getAromaDescriptorColor } from '../../utils/aromaColors';
import { cn } from '../../lib/utils';

export interface SensoryTwinComparison {
  twin: WineDetail;
  priceDelta: number; // twin.price - current.price
  scoreDelta: number; // twin.points - current.points
  isBudgetDupe: boolean; // twin.points >= current.points && twin.price < current.price
  isCheaper: boolean; // twin.price < current.price
}

export interface WineDetailsDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  wine: WineDetail | null;
  cluster: ClusterMeta | null;
  region: RegionMeta | null;
  sensoryTwins: readonly WineDetail[];
  onSelectTwin: (twinId: number) => void;
  onHoverTwin?: (twinId: number | null) => void;
  onBackToCluster?: () => void;
  className?: string;
}

export function computeTwinComparisons(
  currentWine: WineDetail,
  twins: readonly WineDetail[]
): SensoryTwinComparison[] {
  return twins.map((twin) => {
    const priceDelta = twin.price - currentWine.price;
    const scoreDelta = twin.points - currentWine.points;
    const isBudgetDupe = twin.points >= currentWine.points && twin.price < currentWine.price;
    const isCheaper = twin.price < currentWine.price;
    return {
      twin,
      priceDelta,
      scoreDelta,
      isBudgetDupe,
      isCheaper,
    };
  });
}

function getScoreTierBadge(score: number): { label: string; bg: string; text: string } {
  if (score >= 95) {
    return { label: 'Classic (95+)', bg: 'bg-[#ffd700]/20 border-[#ffd700]/50', text: 'text-[#ffd700]' };
  } else if (score >= 92) {
    return { label: 'Premier Cru (92+)', bg: 'bg-[#e5c158]/20 border-[#e5c158]/50', text: 'text-[#e5c158]' };
  } else if (score >= 90) {
    return { label: 'Outstanding (90+)', bg: 'bg-[#d4af37]/20 border-[#d4af37]/50', text: 'text-[#d4af37]' };
  } else if (score >= 85) {
    return { label: 'Very Good (85+)', bg: 'bg-[#a83232]/20 border-[#a83232]/50', text: 'text-[#f48b94]' };
  }
  return { label: 'Everyday (80-84)', bg: 'bg-[#7e5265]/20 border-[#7e5265]/50', text: 'text-[#c0b4c8]' };
}

export const WineDetailsDrawer: React.FC<WineDetailsDrawerProps> = ({
  isOpen,
  onClose,
  wine,
  cluster,
  region,
  sensoryTwins,
  onSelectTwin,
  onHoverTwin,
  onBackToCluster,
  className,
}) => {
  if (!isOpen || !wine) return null;

  const twinComparisons = computeTwinComparisons(wine, sensoryTwins);
  const scoreTier = getScoreTierBadge(wine.points);
  const clusterColor = cluster ? getClusterAromaColor(cluster) : '#e5c158';

  return (
    <aside
      className={cn(
        'pointer-events-auto fixed top-0 right-0 bottom-0 z-30 w-full sm:w-[480px] border-l border-white/10 bg-[#0c0812]/95 p-6 shadow-2xl backdrop-blur-2xl text-[#fdf0d5] flex flex-col justify-between overflow-y-auto select-none transition-transform duration-300 ease-out',
        className
      )}
      onPointerDown={(e) => e.stopPropagation()}
      onWheel={(e) => e.stopPropagation()}
    >
      <div className="space-y-5">
        {/* Top Navigation & Action Bar */}
        <div className="flex items-center justify-between gap-3 border-b border-white/10 pb-3">
          {cluster !== null && onBackToCluster ? (
            <button
              type="button"
              onClick={onBackToCluster}
              className="group flex items-center gap-1.5 rounded-lg border border-white/10 bg-[#160f1d] px-2.5 py-1.5 text-xs text-[#c0b4c8] hover:border-[#e5c158]/50 hover:bg-[#201529] hover:text-white transition shadow-sm"
              title="Return to Cluster Breakdown"
            >
              <ChevronLeft className="h-3.5 w-3.5 text-[#e5c158] transition group-hover:-translate-x-0.5" />
              <span>Back to Cluster:</span>
              <span className="text-[#fdf0d5] font-medium max-w-[190px] truncate">{cluster.title || cluster.name}</span>
            </button>
          ) : (
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#a69aa8]">
              Wine Review
            </span>
          )}

          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-white/10 bg-[#1e1329] p-2 text-[#c0b4c8] hover:bg-[#2b1b3b] hover:text-white transition shadow-sm flex-shrink-0"
            title="Close Drawer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* 1. Wine Identity Header */}
        <div className="space-y-1.5 border-b border-white/10 pb-4">
          <div className="flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 rounded-full shadow-sm flex-shrink-0"
              style={{ backgroundColor: clusterColor }}
            />
            <span className="text-[11px] font-medium uppercase tracking-wider text-[#d4a373]">
              #{wine.id} • {wine.winery}
            </span>
          </div>
          <h2 className="text-xl font-bold leading-snug text-white">
            {wine.title}
          </h2>
          <p className="text-xs text-[#c0b4c8]">
            {wine.variety || 'Fine Wine'}
          </p>
        </div>

        {/* 2. Key Metrics Row: Score, Price, Appellation */}
        <div className="grid grid-cols-3 gap-2.5">
          {/* Score Card */}
          <div className="rounded-xl border border-white/5 bg-[#160f1d] p-3 text-center">
            <span className="text-[10px] text-[#a69aa8] block">Review Score</span>
            <div className="font-mono text-xl font-bold text-[#e5c158] flex items-center justify-center gap-1">
              <Award className="h-4 w-4 text-[#e5c158]" />
              {wine.points}
            </div>
            <span
              className={cn(
                'inline-block rounded px-1.5 py-0.5 text-[9px] font-semibold border mt-1',
                scoreTier.bg,
                scoreTier.text
              )}
            >
              {scoreTier.label}
            </span>
          </div>

          {/* Price Card */}
          <div className="rounded-xl border border-white/5 bg-[#160f1d] p-3 text-center">
            <span className="text-[10px] text-[#a69aa8] block">Bottle Price</span>
            <div className="font-mono text-xl font-bold text-[#2e8b57] flex items-center justify-center gap-0.5">
              ${wine.price.toFixed(0)}
            </div>
            <span className="text-[9px] text-[#87788e] block mt-1">USD (Imputed)</span>
          </div>

          {/* Cluster Card */}
          <div className="rounded-xl border border-white/5 bg-[#160f1d] p-3 text-center flex flex-col justify-center">
            <span className="text-[10px] text-[#a69aa8] block mb-1">Macro Cluster</span>
            <div className="text-xs font-semibold text-[#d4a373] leading-tight">
              {cluster?.title || cluster?.name || 'Grape Cluster'}
            </div>
          </div>
        </div>

        {/* 3. Geographic Appellation Information */}
        {region && (
          <div className="flex items-center gap-2 rounded-xl border border-white/5 bg-[#160f1d] px-3.5 py-2.5 text-xs text-[#c0b4c8]">
            <MapPin className="h-4 w-4 text-[#e5c158] flex-shrink-0" />
            <div className="truncate">
              <span className="font-medium text-white">
                {region.region_1 && region.region_1 !== 'Unknown'
                  ? `${region.region_1}, `
                  : ''}
                {region.province}
              </span>
              <span className="text-[11px] text-[#a69aa8] block">
                Country: <strong>{region.country}</strong>
              </span>
            </div>
          </div>
        )}

        {/* 4. Sommelier Tasting Note */}
        {wine.description && (
          <div className="space-y-1.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#e5c158] flex items-center gap-1.5">
              <Wine className="h-3.5 w-3.5" />
              Sommelier Tasting Note
            </h3>
            <blockquote className="rounded-xl border border-white/5 bg-[#140c1a] p-3.5 text-xs leading-relaxed italic text-[#d6cbdb] shadow-inner">
              "{wine.description}"
            </blockquote>
          </div>
        )}

        {/* Sommelier Palate Structure Profile */}
        {(wine.palate || wine.structure) && (
          <div className="space-y-1.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#e5c158] flex items-center gap-1.5">
              <Activity className="h-3.5 w-3.5" />
              Sommelier Palate Structure
            </h3>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="rounded-xl border border-white/5 bg-[#160f1d] px-3 py-2 flex items-center justify-between">
                <span className="text-[#a69aa8] text-[11px]">Acidity</span>
                <span className={cn(
                  "font-medium capitalize",
                  (wine.palate?.acidity || wine.structure?.acidity) === 'high' ? "text-emerald-400" :
                  (wine.palate?.acidity || wine.structure?.acidity) === 'medium' ? "text-amber-300" :
                  (wine.palate?.acidity || wine.structure?.acidity) === 'low' ? "text-rose-400" : "text-[#7e6e85]"
                )}>
                  {(wine.palate?.acidity || wine.structure?.acidity || 'not_mentioned').replace('_', ' ')}
                </span>
              </div>
              <div className="rounded-xl border border-white/5 bg-[#160f1d] px-3 py-2 flex items-center justify-between">
                <span className="text-[#a69aa8] text-[11px]">Tannins</span>
                <span className={cn(
                  "font-medium capitalize",
                  (wine.palate?.tannins || wine.structure?.tannins) === 'high' ? "text-purple-400" :
                  (wine.palate?.tannins || wine.structure?.tannins) === 'medium' ? "text-amber-300" :
                  (wine.palate?.tannins || wine.structure?.tannins) === 'low' ? "text-blue-300" : "text-[#7e6e85]"
                )}>
                  {(wine.palate?.tannins || wine.structure?.tannins || 'not_mentioned').replace('_', ' ')}
                </span>
              </div>
              <div className="rounded-xl border border-white/5 bg-[#160f1d] px-3 py-2 flex items-center justify-between">
                <span className="text-[#a69aa8] text-[11px]">Body</span>
                <span className={cn(
                  "font-medium capitalize",
                  (wine.palate?.body || wine.structure?.body) === 'full' ? "text-rose-400" :
                  (wine.palate?.body || wine.structure?.body) === 'medium' ? "text-amber-300" :
                  (wine.palate?.body || wine.structure?.body) === 'light' ? "text-sky-300" : "text-[#7e6e85]"
                )}>
                  {(wine.palate?.body || wine.structure?.body || 'not_mentioned').replace('_', ' ')}
                </span>
              </div>
              <div className="rounded-xl border border-white/5 bg-[#160f1d] px-3 py-2 flex items-center justify-between">
                <span className="text-[#a69aa8] text-[11px]">Oak</span>
                <span className={cn(
                  "font-medium capitalize",
                  (wine.palate?.oak || wine.structure?.oak) === 'present' ? "text-[#d4af37]" :
                  (wine.palate?.oak || wine.structure?.oak) === 'absent' ? "text-slate-400" : "text-[#7e6e85]"
                )}>
                  {(wine.palate?.oak || wine.structure?.oak || 'not_mentioned').replace('_', ' ')}
                </span>
              </div>
            </div>
          </div>
        )}

        {/* 5. Matched Aroma Lexicon Tags */}
        {wine.aroma_tags && wine.aroma_tags.length > 0 && (
          <div className="space-y-1.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#e5c158] flex items-center gap-1.5">
              <Tag className="h-3.5 w-3.5" />
              Detected Aromas (UC Davis Lexicon)
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {wine.aroma_tags.map((tag) => {
                const tagColor = getAromaDescriptorColor(tag);
                return (
                  <span
                    key={tag}
                    className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-medium text-[#fdf0d5] shadow-sm transition-colors"
                    style={{
                      backgroundColor: `${tagColor}22`,
                      borderColor: `${tagColor}55`,
                    }}
                  >
                    <span
                      className="h-1.5 w-1.5 rounded-full"
                      style={{ backgroundColor: tagColor }}
                    />
                    {tag}
                  </span>
                );
              })}
            </div>
          </div>
        )}

        {/* 6. Feature 19: Top 5 Sensory Twins & Budget Dupes */}
        <div className="space-y-2.5 pt-2 border-t border-white/10">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#e5c158] flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5" />
              Top 5 Sensory Twins (Cosines Nearest)
            </h3>
            <span className="text-[10px] text-[#a69aa8]">
              Hover to preview • Click to inspect
            </span>
          </div>

          <div className="space-y-2">
            {twinComparisons.length === 0 ? (
              <div className="rounded-xl border border-white/5 bg-[#160f1d] p-4 text-center text-xs text-[#a69aa8] italic">
                No sensory twins match the current filter.
              </div>
            ) : (
              twinComparisons.map(({ twin, priceDelta, scoreDelta, isBudgetDupe, isCheaper }) => {
                return (
                  <div
                    key={twin.id}
                    onClick={() => onSelectTwin(twin.id)}
                    onMouseEnter={() => onHoverTwin?.(twin.id)}
                    onMouseLeave={() => onHoverTwin?.(null)}
                    className={cn(
                      'group relative cursor-pointer rounded-xl border p-3 transition-all duration-200',
                      isBudgetDupe
                        ? 'border-[#2e8b57] bg-gradient-to-r from-[#112519] to-[#160f1d] hover:border-[#4ade80] shadow-lg'
                        : 'border-white/5 bg-[#160f1d] hover:border-[#e5c158]/50 hover:bg-[#201529]'
                    )}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="space-y-0.5 truncate">
                        <div className="flex items-center gap-1.5">
                          <span className="text-[10px] font-medium text-[#d4a373]">
                            #{twin.id}
                          </span>
                          <h4 className="text-xs font-semibold text-white truncate group-hover:text-[#e5c158] transition">
                            {twin.title}
                          </h4>
                        </div>
                        <p className="text-[11px] text-[#a69aa8] truncate">
                          {twin.winery} • {twin.variety}
                        </p>
                      </div>

                      <div className="flex flex-col items-end flex-shrink-0">
                        <div className="font-mono text-xs font-bold text-[#e5c158]">
                          {twin.points} pts
                        </div>
                        <div className="font-mono text-xs font-semibold text-white">
                          ${twin.price.toFixed(0)}
                        </div>
                      </div>
                    </div>

                    {/* Highlights Row: Budget Dupe or Savings/Upgrade Badge */}
                    <div className="mt-2 flex items-center justify-between pt-1.5 border-t border-white/5">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        {isBudgetDupe ? (
                          <span className="inline-flex items-center gap-1 rounded-md bg-[#2e8b57]/30 border border-[#2e8b57] px-2 py-0.5 text-[10px] font-bold text-[#4ade80] shadow-sm">
                            <TrendingDown className="h-3 w-3" />
                            🎯 BUDGET DUPE: Save ${Math.abs(priceDelta).toFixed(0)}
                            {scoreDelta > 0 && ` (+${scoreDelta} pts)`}
                          </span>
                        ) : isCheaper ? (
                          <span className="inline-flex items-center gap-1 rounded-md bg-[#2e8b57]/20 border border-[#2e8b57]/40 px-2 py-0.5 text-[10px] font-medium text-[#4ade80]">
                            <TrendingDown className="h-3 w-3" />
                            -${Math.abs(priceDelta).toFixed(0)} cheaper
                          </span>
                        ) : scoreDelta > 0 ? (
                          <span className="inline-flex items-center gap-1 rounded-md bg-[#e5c158]/20 border border-[#e5c158]/40 px-2 py-0.5 text-[10px] font-medium text-[#e5c158]">
                            <TrendingUp className="h-3 w-3" />
                            +{scoreDelta} pts upgrade
                          </span>
                        ) : (
                          <span className="text-[10px] text-[#87788e]">
                            Flavor profile match
                          </span>
                        )}
                      </div>

                      <span className="inline-flex items-center gap-1 text-[10px] font-medium text-[#c0b4c8] group-hover:text-white transition">
                        Inspect <ArrowRight className="h-3 w-3" />
                      </span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>

      {/* Footer Navigation Tip */}
      <div className="mt-6 pt-4 border-t border-white/10 text-center text-[10px] text-[#87788e]">
        Click any sensory twin above to re-center the 3D camera and explore its neighborhood.
      </div>
    </aside>
  );
};

export default WineDetailsDrawer;
