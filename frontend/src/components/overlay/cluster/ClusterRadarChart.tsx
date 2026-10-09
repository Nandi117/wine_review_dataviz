/**
 * frontend/src/components/overlay/cluster/ClusterRadarChart.tsx
 *
 * Interactive Sommelier Sensory Spider / Radar Chart.
 * Maps 6 dimensions: Fruity, Earthy & Mineral, Herbal & Floral,
 * Spice & Oak, Body & Richness, Structure & Acid.
 *
 * Includes concentric polygonal gridlines, radial spokes, animated
 * glow polygon tinted with the cluster color, and weighted aroma descriptor pills.
 */

import React, { useState } from 'react';
import type { RadarDimension } from '../../../utils/clusterAnalytics';
import { Sparkles, Info } from 'lucide-react';

interface ClusterRadarChartProps {
  dimensions: RadarDimension[];
  topAromas: { name: string; weight: number }[];
  accentColor: string;
}

export const ClusterRadarChart: React.FC<ClusterRadarChartProps> = ({
  dimensions,
  topAromas,
  accentColor,
}) => {
  const [activeAxis, setActiveAxis] = useState<RadarDimension | null>(null);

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

  // Data polygon coordinates
  const dataPoints = dimensions.map((dim, i) => getCoordinates(i, dim.score));
  const dataPolygon = dataPoints.map((p) => `${p.x},${p.y}`).join(' ');

  return (
    <div className="space-y-3.5">
      <div className="flex items-center justify-between">
        <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#e5c158]">
          <Sparkles className="h-3.5 w-3.5 text-[#e5c158]" />
          <span>Sensory Aroma Profile</span>
        </h4>
        <span className="text-[10px] text-[#a69aa8]">Radar Analysis</span>
      </div>

      {/* Spider / Radar SVG Visual */}
      <div className="relative flex flex-col items-center justify-center rounded-xl border border-white/5 bg-[#140d1a]/80 p-2 shadow-inner backdrop-blur-md">
        <svg
          viewBox={`0 0 ${size} ${size}`}
          className="w-full max-w-[280px] h-auto overflow-visible select-none"
        >
          <defs>
            <radialGradient id="radarRadialGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor={accentColor} stopOpacity="0.45" />
              <stop offset="85%" stopColor={accentColor} stopOpacity="0.12" />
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

          {/* Filled Data Polygon with sommelier tint */}
          <polygon
            points={dataPolygon}
            fill="url(#polygonGradient)"
            stroke={accentColor}
            strokeWidth="2.5"
            strokeLinejoin="round"
            filter="url(#radarGlow)"
            className="transition-all duration-300"
          />

          {/* Vertex Points & Interactive Targets */}
          {dataPoints.map((p, i) => {
            const dim = dimensions[i];
            const isHovered = activeAxis?.axis === dim.axis;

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
                  onMouseEnter={() => setActiveAxis(dim)}
                  onMouseLeave={() => setActiveAxis(null)}
                />
              </g>
            );
          })}

          {/* Axis Label Text */}
          {dimensions.map((dim, i) => {
            const { x, y, angle } = getCoordinates(i, 122);
            const isHovered = activeAxis?.axis === dim.axis;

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
                onMouseEnter={() => setActiveAxis(dim)}
                onMouseLeave={() => setActiveAxis(null)}
              >
                {dim.axis}
              </text>
            );
          })}
        </svg>

        {/* Hover Dimension Detail Tooltip / Description bar */}
        <div className="mt-2 min-h-[28px] w-full flex items-center justify-center px-2 py-1 rounded-md bg-white/5 border border-white/5 text-center">
          {activeAxis ? (
            <div className="flex items-center gap-1.5 text-[11px] text-[#fdf0d5]">
              <span className="font-semibold text-[#e5c158]">{activeAxis.axis}:</span>
              <span>{activeAxis.description}</span>
              <span className="ml-1 rounded px-1.5 py-0.2 bg-[#e5c158]/20 text-[#e5c158] font-bold text-[10px]">
                {activeAxis.score}/100
              </span>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 text-[10px] text-[#a69aa8]">
              <Info className="h-3 w-3 text-[#e5c158]/70" />
              <span>Hover over vertices to inspect sensory components</span>
            </div>
          )}
        </div>
      </div>

      {/* Ranked TF-IDF Aroma Descriptor Pills */}
      <div className="space-y-1.5">
        <span className="text-[11px] font-medium text-[#c0b4c8]">Top Characteristic Aromas:</span>
        <div className="flex flex-wrap gap-1.5">
          {topAromas.map((aroma) => (
            <div
              key={aroma.name}
              className="group relative flex items-center gap-1.5 rounded-lg border border-white/5 bg-[#17101e]/90 px-2 py-1 text-[11px] text-[#fdf0d5] shadow-sm transition hover:border-[#e5c158]/40 hover:bg-[#231730]"
            >
              <span
                className="h-1.5 w-1.5 rounded-full"
                style={{ backgroundColor: accentColor }}
              />
              <span className="capitalize font-medium">{aroma.name}</span>
              <span className="text-[9.5px] text-[#a69aa8] font-mono group-hover:text-[#e5c158]">
                {aroma.weight}%
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
