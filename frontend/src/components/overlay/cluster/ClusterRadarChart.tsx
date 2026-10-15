/**
 * frontend/src/components/overlay/cluster/ClusterRadarChart.tsx
 *
 * Interactive Sommelier Sensory Spider / Radar Chart with Cellar Baseline.
 * Maps 6 dimensions: Fruity, Earthy & Mineral, Herbal & Floral,
 * Spice & Oak, Body & Richness, Structure & Acid.
 *
 * Includes:
 * - Dual polygon comparison: Active Cluster vs. Cellar-Wide Baseline
 * - Concentric polygonal gridlines and radial spokes
 * - Interactive vertices displaying sommelier deltas vs cellar average
 * - Interactive UC Davis aroma pills clickable to isolate wines in 3D
 */

import React, { useState } from 'react';
import type { RadarDimension, EnrichedAroma } from '../../../utils/clusterAnalytics';
import { Sparkles, Info, X, Filter } from 'lucide-react';

interface ClusterRadarChartProps {
  dimensions: RadarDimension[];
  cellarBaseline?: RadarDimension[];
  topAromas: EnrichedAroma[];
  accentColor: string;
  selectedAroma?: string | null;
  onAromaClick?: (aroma: string) => void;
}

export const ClusterRadarChart: React.FC<ClusterRadarChartProps> = ({
  dimensions,
  cellarBaseline,
  topAromas,
  accentColor,
  selectedAroma,
  onAromaClick,
}) => {
  const [activeAxisIndex, setActiveAxisIndex] = useState<number | null>(null);

  // SVG Radar layout parameters
  const size = 300;
  const center = size / 2;
  const radius = 100;
  const totalAxes = dimensions.length;

  if (totalAxes < 3) return null;

  // Compute (x, y) coordinates for any axis and score (0 to 100)
  const getCoordinates = (index: number, score: number) => {
    // Start at -90deg (top / 12 o'clock)
    const angle = (Math.PI * 2 / totalAxes) * index - Math.PI / 2;
    const r = (score / 100) * radius;
    const x = center + r * Math.cos(angle);
    const y = center + r * Math.sin(angle);
    return { x, y, angle };
  };

  // Concentric polygon grid levels (25%, 50%, 75%, 100%)
  const gridLevels = [25, 50, 75, 100];
  const gridPolygons = gridLevels.map((level) => {
    return dimensions
      .map((_, i) => {
        const { x, y } = getCoordinates(i, level);
        return `${x},${y}`;
      })
      .join(' ');
  });

  // Active cluster data polygon coordinates
  const dataPoints = dimensions.map((dim, i) => getCoordinates(i, dim.score));
  const dataPolygon = dataPoints.map((p) => `${p.x},${p.y}`).join(' ');

  // Cellar Baseline polygon coordinates
  const baselinePoints = cellarBaseline && cellarBaseline.length === totalAxes
    ? cellarBaseline.map((dim, i) => getCoordinates(i, dim.score))
    : [];
  const baselinePolygon = baselinePoints.map((p) => `${p.x},${p.y}`).join(' ');

  const activeDim = activeAxisIndex !== null ? dimensions[activeAxisIndex] : null;
  const activeBaseline = activeAxisIndex !== null && cellarBaseline ? cellarBaseline[activeAxisIndex] : null;
  const activeDelta = activeDim && activeBaseline ? activeDim.score - activeBaseline.score : null;

  return (
    <div className="space-y-3.5">
      {/* Section Header with Comparison Legend */}
      <div className="flex items-center justify-between">
        <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#e5c158]">
          <Sparkles className="h-3.5 w-3.5 text-[#e5c158]" />
          <span>Sensory Aroma Profile</span>
        </h4>

        {/* Legend */}
        <div className="flex items-center gap-3 text-[10px]">
          <span className="flex items-center gap-1 text-[#fdf0d5]">
            <span
              className="inline-block h-2 w-2 rounded-full"
              style={{ backgroundColor: accentColor }}
            />
            <span>Cluster</span>
          </span>
          <span className="flex items-center gap-1 text-[#a69aa8]">
            <span className="inline-block w-2.5 border-b border-dashed border-white/60" />
            <span>Cellar Avg</span>
          </span>
        </div>
      </div>

      {/* Spider / Radar SVG Visual */}
      <div className="relative flex flex-col items-center justify-center rounded-xl border border-white/5 bg-[#140d1a]/80 p-2 shadow-inner backdrop-blur-md">
        <svg
          viewBox={`0 0 ${size} ${size}`}
          className="w-full max-w-[280px] h-auto overflow-visible select-none"
        >
          <defs>
            <radialGradient id="radarRadialGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor={accentColor} stopOpacity="0.40" />
              <stop offset="85%" stopColor={accentColor} stopOpacity="0.10" />
              <stop offset="100%" stopColor={accentColor} stopOpacity="0.0" />
            </radialGradient>
            <linearGradient id="polygonGradient" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor={accentColor} stopOpacity="0.55" />
              <stop offset="100%" stopColor={accentColor} stopOpacity="0.25" />
            </linearGradient>
            <filter id="radarGlow" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="3" result="blur" />
              <feComposite in="SourceGraphic" in2="blur" operator="over" />
            </filter>
          </defs>

          {/* Background Ambient Glow */}
          <circle cx={center} cy={center} r={radius} fill="url(#radarRadialGlow)" />

          {/* Concentric Guide Polygons */}
          {gridPolygons.map((points, idx) => (
            <polygon
              key={idx}
              points={points}
              fill="none"
              stroke="rgba(255, 255, 255, 0.08)"
              strokeWidth="1"
              strokeDasharray={idx === gridPolygons.length - 1 ? 'none' : '2,2'}
            />
          ))}

          {/* Axis Spokes from center to edge */}
          {dimensions.map((_, i) => {
            const edge = getCoordinates(i, 100);
            return (
              <line
                key={i}
                x1={center}
                y1={center}
                x2={edge.x}
                y2={edge.y}
                stroke="rgba(255, 255, 255, 0.12)"
                strokeWidth="1"
              />
            );
          })}

          {/* Cellar Baseline Polygon (Dashed Neutral Line) */}
          {baselinePolygon && (
            <polygon
              points={baselinePolygon}
              fill="rgba(255, 255, 255, 0.05)"
              stroke="rgba(255, 255, 255, 0.45)"
              strokeWidth="1.5"
              strokeDasharray="4,3"
              strokeLinejoin="round"
            />
          )}

          {/* Filled Cluster Data Polygon with sommelier tint */}
          <polygon
            points={dataPolygon}
            fill="url(#polygonGradient)"
            stroke={accentColor}
            strokeWidth="2.5"
            strokeLinejoin="round"
            filter="url(#radarGlow)"
            className="transition-all duration-300"
          />

          {/* Cellar Baseline Vertices */}
          {baselinePoints.map((p, i) => (
            <circle
              key={`base-${i}`}
              cx={p.x}
              cy={p.y}
              r={2.5}
              fill="rgba(255, 255, 255, 0.6)"
              stroke="#0c0812"
              strokeWidth="1"
            />
          ))}

          {/* Vertex Points & Interactive Targets */}
          {dataPoints.map((p, i) => {
            const isHovered = activeAxisIndex === i;

            return (
              <g key={i}>
                <circle
                  cx={p.x}
                  cy={p.y}
                  r={isHovered ? 6 : 4}
                  fill={isHovered ? '#ffffff' : accentColor}
                  stroke="#0c0812"
                  strokeWidth="2"
                  className="transition-all duration-200 cursor-pointer"
                  onMouseEnter={() => setActiveAxisIndex(i)}
                  onMouseLeave={() => setActiveAxisIndex(null)}
                />
              </g>
            );
          })}

          {/* Axis Label Text */}
          {dimensions.map((dim, i) => {
            const { x, y, angle } = getCoordinates(i, 122);
            const isHovered = activeAxisIndex === i;

            // Anchor text based on angle
            let textAnchor: 'middle' | 'start' | 'end' = 'middle';
            if (Math.cos(angle) > 0.3) textAnchor = 'start';
            else if (Math.cos(angle) < -0.3) textAnchor = 'end';

            return (
              <text
                key={i}
                x={x}
                y={y + 3}
                textAnchor={textAnchor}
                className="cursor-pointer transition-colors duration-200"
                fill={isHovered ? '#ffffff' : '#c0b4c8'}
                fontSize="9.5"
                fontWeight={isHovered ? '600' : '500'}
                onMouseEnter={() => setActiveAxisIndex(i)}
                onMouseLeave={() => setActiveAxisIndex(null)}
              >
                {dim.axis}
              </text>
            );
          })}
        </svg>

        {/* Hover Dimension Detail Tooltip with Baseline Delta */}
        <div className="mt-2 min-h-[30px] w-full flex items-center justify-center px-2 py-1 rounded-md bg-white/5 border border-white/5 text-center">
          {activeDim ? (
            <div className="flex flex-wrap items-center justify-center gap-1.5 text-[11px] text-[#fdf0d5]">
              <span className="font-semibold text-[#e5c158]">{activeDim.axis}:</span>
              <span>{activeDim.score}/100</span>
              {activeBaseline && (
                <span className="text-[10px] text-[#a69aa8]">
                  (Cellar: {activeBaseline.score}/100,{' '}
                  <span
                    className={
                      (activeDelta ?? 0) >= 0 ? 'text-[#2ecc71] font-semibold' : 'text-[#e74c3c] font-semibold'
                    }
                  >
                    {(activeDelta ?? 0) >= 0 ? `+${activeDelta}` : activeDelta}%
                  </span>
                  )
                </span>
              )}
            </div>
          ) : (
            <div className="flex items-center gap-1.5 text-[10px] text-[#a69aa8]">
              <Info className="h-3 w-3 text-[#e5c158]/70" />
              <span>Hover vertices to compare cluster vs. cellar baseline</span>
            </div>
          )}
        </div>
      </div>

      {/* Top Characteristic Aromas with Clickable Interactive Pills (Concept C) */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-medium text-[#c0b4c8]">
            Key Aromas <span className="text-[9.5px] text-[#a69aa8]">(Click to isolate in 3D)</span>:
          </span>
          {selectedAroma && onAromaClick && (
            <button
              type="button"
              onClick={() => onAromaClick(selectedAroma)}
              className="flex items-center gap-1 text-[10px] text-[#e5c158] hover:underline"
            >
              <X className="h-2.5 w-2.5" />
              <span>Clear Filter</span>
            </button>
          )}
        </div>

        {/* Active aroma filter banner */}
        {selectedAroma && (
          <div className="flex items-center justify-between rounded-lg border border-[#e5c158]/30 bg-[#e5c158]/10 px-2.5 py-1 text-xs text-[#e5c158]">
            <div className="flex items-center gap-1.5">
              <Filter className="h-3 w-3" />
              <span>
                Isolating aroma: <strong className="capitalize">{selectedAroma}</strong>
              </span>
            </div>
            {onAromaClick && (
              <button
                type="button"
                onClick={() => onAromaClick(selectedAroma)}
                className="hover:text-white"
                title="Clear aroma filter"
              >
                <X className="h-3 w-3" />
              </button>
            )}
          </div>
        )}

        <div className="flex flex-wrap gap-1.5">
          {topAromas.map((aroma) => {
            const isSelected = selectedAroma?.toLowerCase() === aroma.name.toLowerCase();

            return (
              <button
                type="button"
                key={aroma.name}
                onClick={() => onAromaClick && onAromaClick(aroma.name)}
                className={`group relative flex items-center gap-1.5 rounded-lg border px-2 py-1 text-[11px] transition cursor-pointer select-none ${
                  isSelected
                    ? 'border-[#e5c158] bg-[#e5c158]/20 text-white shadow-md ring-1 ring-[#e5c158]/50'
                    : 'border-white/5 bg-[#17101e]/90 text-[#fdf0d5] hover:border-white/20 hover:bg-[#231730]'
                }`}
                title={`Click to isolate "${aroma.name}" (${aroma.family})`}
              >
                <span
                  className="h-1.5 w-1.5 rounded-full flex-shrink-0"
                  style={{ backgroundColor: aroma.familyColor || accentColor }}
                />
                <span className="capitalize font-medium">{aroma.name}</span>
                <span className="text-[9.5px] text-[#a69aa8] font-mono group-hover:text-[#e5c158]">
                  {aroma.weight}%
                </span>
                {isSelected && <X className="h-3 w-3 ml-0.5 text-[#e5c158]" />}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export default ClusterRadarChart;
