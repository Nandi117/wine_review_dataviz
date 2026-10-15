/**
 * frontend/src/components/overlay/cluster/ClusterPalateMatrix.tsx
 *
 * Tactile Sommelier Palate Structure Matrix.
 * Visualizes the 4 foundational tactile structural dimensions:
 * - Acidity (Low / Medium / High)
 * - Tannins (Low / Medium / High)
 * - Body (Light / Medium / Full)
 * - Oak Influence (Toasted Oak vs. Un-oaked)
 *
 * Derived from grounded LLM distillation of sommelier tasting notes across the cluster.
 */

import React from 'react';
import type { PalateStructureMatrix, PalateAxisData } from '../../../utils/clusterAnalytics';
import { Activity, Shield, Sparkles, Flame, Droplet } from 'lucide-react';

interface ClusterPalateMatrixProps {
  matrix: PalateStructureMatrix;
  accentColor: string;
}

interface GaugeRowProps {
  icon: React.ReactNode;
  axisData: PalateAxisData;
  accentColor: string;
}

const GaugeRow: React.FC<GaugeRowProps> = ({ icon, axisData, accentColor }) => {
  return (
    <div className="space-y-1.5 rounded-xl border border-white/5 bg-[#140d1a]/80 p-2.5 backdrop-blur-md">
      <div className="flex items-center justify-between text-xs">
        <div className="flex items-center gap-1.5 font-medium text-[#fdf0d5]">
          <span className="text-[#e5c158]">{icon}</span>
          <span>{axisData.axis}</span>
        </div>
        <span
          className="rounded-full px-2 py-0.5 text-[10px] font-semibold tracking-wide border"
          style={{
            borderColor: `${accentColor}40`,
            backgroundColor: `${accentColor}18`,
            color: accentColor,
          }}
        >
          {axisData.dominantLevel} ({axisData.dominantPercentage}%)
        </span>
      </div>

      {/* Segmented Distribution Bar */}
      <div className="h-2 w-full overflow-hidden rounded-full bg-white/5 flex gap-0.5 p-0.5 border border-white/5">
        {axisData.levels.map((lvl, idx) => {
          if (lvl.percentage <= 0) return null;
          // Opacity variation for levels
          const opacity = idx === 0 ? '1.0' : idx === 1 ? '0.7' : '0.4';
          return (
            <div
              key={lvl.level}
              style={{
                width: `${lvl.percentage}%`,
                backgroundColor: accentColor,
                opacity,
              }}
              title={`${axisData.axis} ${lvl.level}: ${lvl.percentage}% (${lvl.count.toLocaleString()} wines)`}
              className="h-full rounded-sm transition-all duration-300 hover:brightness-125"
            />
          );
        })}
      </div>

      {/* Level Labels & Sub-percentages */}
      <div className="flex items-center justify-between text-[9.5px] text-[#a69aa8] px-0.5">
        {axisData.levels.map((lvl) => (
          <span key={lvl.level} className="flex items-center gap-1">
            <span className="text-[#c0b4c8]">{lvl.level}:</span>
            <span className="font-mono text-[#fdf0d5] font-medium">{lvl.percentage}%</span>
          </span>
        ))}
      </div>
    </div>
  );
};

export const ClusterPalateMatrix: React.FC<ClusterPalateMatrixProps> = ({ matrix, accentColor }) => {
  if (!matrix) return null;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#e5c158]">
          <span
            className="h-2 w-2 rounded-full"
            style={{ backgroundColor: accentColor || '#e5c158' }}
          />
          <Activity className="h-3.5 w-3.5 text-[#e5c158]" />
          <span>Palate Structure Matrix</span>
        </h4>
        <span className="text-[10px] text-[#a69aa8]">Tactile Sommelier Profile</span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
        {/* 1. Acidity Gauge */}
        <GaugeRow
          icon={<Droplet className="h-3.5 w-3.5" />}
          axisData={matrix.acidity}
          accentColor="#38bdf8"
        />

        {/* 2. Tannins Gauge */}
        <GaugeRow
          icon={<Shield className="h-3.5 w-3.5" />}
          axisData={matrix.tannins}
          accentColor="#f43f5e"
        />

        {/* 3. Body Gauge */}
        <GaugeRow
          icon={<Sparkles className="h-3.5 w-3.5" />}
          axisData={matrix.body}
          accentColor="#a855f7"
        />

        {/* 4. Oak Presence Gauge */}
        <GaugeRow
          icon={<Flame className="h-3.5 w-3.5" />}
          axisData={matrix.oak}
          accentColor="#f59e0b"
        />
      </div>
    </div>
  );
};

export default ClusterPalateMatrix;
