/**
 * frontend/src/components/overlay/ClusterDetailsDrawer.tsx
 *
 * Slide-out Macro Cluster Breakdown Drawer.
 * Revealed when a cluster is selected in the HUD or via 3D cluster sphere click.
 * Displays:
 * - Macro Cluster Header (Color badge, Cluster ID, Title, Dominant Type, Population % & Count)
 * - Key Metrics Row (Average/Median Score, Average/Median Bottle Price)
 * - Palate Structure Matrix (Tactile gauges: Acidity, Tannins, Body, Oak presence)
 * - Sensory Aroma Profile (Spider/Radar Chart with Cellar Baseline + Clickable Aroma Pills)
 * - Grape Varietals Composition (Dominant Variety + Proportional Progress Bar + Click-to-Filter)
 * - Score & Price Tier Distributions
 * - Geographic Terroir (Leading Countries & Appellations with Click-to-Filter)
 */

import React, { useMemo } from 'react';
import {
  X,
  Award,
  DollarSign,
} from 'lucide-react';
import type { ClusterMeta, WineDataset } from '../../types/wine';
import { SOMMELIER_PALETTE } from '../canvas/InstancedWines';
import { computeClusterBreakdown } from '../../utils/clusterAnalytics';
import { ClusterPalateMatrix } from './cluster/ClusterPalateMatrix';
import { ClusterRadarChart } from './cluster/ClusterRadarChart';
import { ClusterVarietalBreakdown } from './cluster/ClusterVarietalBreakdown';
import { ClusterDistributionCharts } from './cluster/ClusterDistributionCharts';
import { ClusterTerroirBreakdown } from './cluster/ClusterTerroirBreakdown';
import { cn } from '../../lib/utils';

export interface ClusterDetailsDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  cluster: ClusterMeta | null;
  dataset: WineDataset | null;
  className?: string;
  // Interactive drill-down filtering props (Concepts C & E)
  selectedAroma?: string | null;
  onSelectAroma?: (aroma: string) => void;
  selectedVariety?: string | null;
  onSelectVariety?: (variety: string) => void;
  selectedCountry?: string | null;
  onSelectCountry?: (country: string) => void;
}

export const ClusterDetailsDrawer: React.FC<ClusterDetailsDrawerProps> = ({
  isOpen,
  onClose,
  cluster,
  dataset,
  className,
  selectedAroma,
  onSelectAroma,
  selectedVariety,
  onSelectVariety,
  selectedCountry,
  onSelectCountry,
}) => {
  // Compute breakdown analytics memoized
  const breakdown = useMemo(() => {
    if (!cluster) return null;
    return computeClusterBreakdown(
      cluster.id,
      cluster,
      dataset?.meta?.wines,
      dataset?.meta?.regions
    );
  }, [cluster, dataset]);

  // If not open or no cluster selected, render nothing
  if (!isOpen || !cluster) return null;

  const clusterColor = SOMMELIER_PALETTE[cluster.id % SOMMELIER_PALETTE.length] || '#e5c158';

  const totalReviews = dataset?.meta?.record_count || dataset?.header?.recordCount || 129971;
  const wineCount = cluster.count || breakdown?.totalWines || 0;
  const percentage = cluster.percentage !== undefined
    ? (cluster.percentage < 1 ? (cluster.percentage * 100).toFixed(1) : cluster.percentage.toFixed(1))
    : ((wineCount / totalReviews) * 100).toFixed(1);

  return (
    <aside
      className={cn(
        'pointer-events-auto fixed top-0 right-0 bottom-0 z-30 w-full sm:w-[480px] border-l border-white/10 bg-[#0c0812]/95 p-6 shadow-2xl backdrop-blur-2xl text-[#fdf0d5] flex flex-col justify-between overflow-y-auto select-none transition-transform duration-300 ease-out',
        className
      )}
      onPointerDown={(e) => e.stopPropagation()}
      onWheel={(e) => e.stopPropagation()}
    >
      <div className="space-y-6">
        {/* 1. Cluster Header with Close Button */}
        <div className="flex items-start justify-between gap-4 border-b border-white/10 pb-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <span
                className="h-3 w-3 rounded-full shadow-sm"
                style={{ backgroundColor: clusterColor }}
              />
              <span className="text-[11px] font-semibold uppercase tracking-wider text-[#d4a373]">
                Macro Cluster #{cluster.id}
              </span>
              {cluster.dominant_type && (
                <span className="rounded-full bg-white/5 border border-white/10 px-2 py-0.5 text-[10px] text-[#fdf0d5]">
                  {cluster.dominant_type}
                </span>
              )}
            </div>

            <h2 className="text-xl font-bold leading-snug text-white">
              {cluster.title || cluster.name}
            </h2>

            <p className="text-xs text-[#c0b4c8] flex items-center gap-2">
              <span>{wineCount.toLocaleString()} wines</span>
              <span>•</span>
              <span className="text-[#e5c158] font-medium">{percentage}% of collection</span>
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-white/10 bg-[#1e1329] p-2 text-[#c0b4c8] hover:bg-[#2b1b3b] hover:text-white transition shadow-sm flex-shrink-0"
            title="Close Cluster Breakdown"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* 2. Key Metrics Summary Cards */}
        <div className="grid grid-cols-2 gap-2.5">
          {/* Points Metric */}
          <div className="rounded-xl border border-white/5 bg-[#160f1d] p-3 text-center">
            <span className="text-[10px] text-[#a69aa8] block flex items-center justify-center gap-1">
              <Award className="h-3 w-3 text-[#e5c158]" />
              <span>Score Benchmark</span>
            </span>
            <div className="mt-1 flex items-baseline justify-center gap-2">
              <span className="text-xl font-bold text-white">
                {cluster.avg_points ? cluster.avg_points.toFixed(1) : '88.5'}
              </span>
              <span className="text-[10px] text-[#c0b4c8]">
                (Med: {cluster.median_points ?? '88'})
              </span>
            </div>
            <span className="text-[9.5px] text-[#e5c158] block mt-0.5">Points Avg</span>
          </div>

          {/* Price Metric */}
          <div className="rounded-xl border border-white/5 bg-[#160f1d] p-3 text-center">
            <span className="text-[10px] text-[#a69aa8] block flex items-center justify-center gap-1">
              <DollarSign className="h-3 w-3 text-[#e5c158]" />
              <span>Bottle Price Benchmark</span>
            </span>
            <div className="mt-1 flex items-baseline justify-center gap-2">
              <span className="text-xl font-bold text-white">
                ${cluster.avg_price ? cluster.avg_price.toFixed(0) : '35'}
              </span>
              <span className="text-[10px] text-[#c0b4c8]">
                (Med: ${cluster.median_price ?? '28'})
              </span>
            </div>
            <span className="text-[9.5px] text-[#d4af37] block mt-0.5">USD Avg</span>
          </div>
        </div>

        {/* 3. Concept A: Palate Structure Matrix */}
        {breakdown?.palateStructure && (
          <div className="border-t border-white/10 pt-4">
            <ClusterPalateMatrix
              matrix={breakdown.palateStructure}
              accentColor={clusterColor}
            />
          </div>
        )}

        {/* 4. Concept B & C: Sensory Aroma Radar (Dual Baseline) & Clickable Aroma Pills */}
        {breakdown?.radarDimensions && (
          <div className="border-t border-white/10 pt-4">
            <ClusterRadarChart
              dimensions={breakdown.radarDimensions}
              cellarBaseline={breakdown.cellarBaselineDimensions}
              topAromas={breakdown.topAromas}
              accentColor={clusterColor}
              selectedAroma={selectedAroma}
              onAromaClick={onSelectAroma}
            />
          </div>
        )}

        {/* 5. Concept E: Grape Varietals Composition (Clickable Drill-Down) */}
        {breakdown?.varieties && (
          <div className="border-t border-white/10 pt-4">
            <ClusterVarietalBreakdown
              varieties={breakdown.varieties}
              dominantVariety={cluster.grape_variety_dominant}
              accentColor={clusterColor}
              selectedVariety={selectedVariety}
              onSelectVariety={onSelectVariety}
            />
          </div>
        )}

        {/* 6. Score Quality & Price Distributions */}
        {breakdown?.scoreTiers && breakdown?.priceTiers && (
          <div className="border-t border-white/10 pt-4">
            <ClusterDistributionCharts
              priceTiers={breakdown.priceTiers}
              scoreTiers={breakdown.scoreTiers}
              avgPrice={cluster.avg_price}
              medianPrice={cluster.median_price}
              avgPoints={cluster.avg_points}
              medianPoints={cluster.median_points}
              accentColor={clusterColor}
            />
          </div>
        )}

        {/* 7. Concept E: Geographic Terroir Origin (Clickable Drill-Down) */}
        {breakdown?.topCountries && (
          <div className="border-t border-white/10 pt-4">
            <ClusterTerroirBreakdown
              topCountries={breakdown.topCountries}
              topAppellations={breakdown.topAppellations}
              accentColor={clusterColor}
              selectedCountry={selectedCountry}
              onSelectCountry={onSelectCountry}
            />
          </div>
        )}
      </div>

      {/* Footer Navigation Note */}
      <div className="mt-6 border-t border-white/10 pt-4 text-center">
        <p className="text-[11px] text-[#a69aa8]">
          Click any individual wine node in 3D to inspect tasting notes & budget twins.
        </p>
      </div>
    </aside>
  );
};

export default ClusterDetailsDrawer;
