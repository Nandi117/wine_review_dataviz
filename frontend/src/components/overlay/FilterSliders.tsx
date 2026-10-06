/**
 * frontend/src/components/overlay/FilterSliders.tsx
 *
 * Interactive Dual Filter Sliders (Feature 17 & 18):
 * - Score range filter (80 to 100 points, step 1) with quick benchmark presets.
 * - Non-linear power-transformed price range filter ($4 to $3,300 USD)
 *   providing fine-grained precision for the $10-$80 everyday wine range.
 * - Quick price presets: Value (<$25), Boutique ($25-$60), Cellar ($60-$150), Icon ($150+).
 * - Instant GPU uniform synchronization with zero CPU latency.
 */

import React, { useCallback } from 'react';
import { DollarSign, Award } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface FilterSlidersProps {
  scoreRange: [number, number];
  priceRange: [number, number];
  minScore?: number;
  maxScore?: number;
  minPrice?: number;
  maxPrice?: number;
  onScoreChange: (range: [number, number]) => void;
  onPriceChange: (range: [number, number]) => void;
  className?: string;
}

const POWER_EXPONENT = 2.8;

export function sliderToPrice(norm: number, min: number = 4, max: number = 3300): number {
  const t = Math.max(0, Math.min(1, norm));
  return Math.round(min + Math.pow(t, POWER_EXPONENT) * (max - min));
}

export function priceToSlider(price: number, min: number = 4, max: number = 3300): number {
  const clamped = Math.max(min, Math.min(max, price));
  return Math.pow((clamped - min) / (max - min), 1.0 / POWER_EXPONENT);
}

export const FilterSliders: React.FC<FilterSlidersProps> = ({
  scoreRange,
  priceRange,
  minScore = 80,
  maxScore = 100,
  minPrice = 4,
  maxPrice = 3300,
  onScoreChange,
  onPriceChange,
  className,
}) => {
  const [currentMinScore, currentMaxScore] = scoreRange;
  const [currentMinPrice, currentMaxPrice] = priceRange;

  // Score handlers
  const handleMinScoreChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const val = parseInt(e.target.value, 10);
      const nextMin = Math.min(val, currentMaxScore);
      onScoreChange([nextMin, currentMaxScore]);
    },
    [currentMaxScore, onScoreChange]
  );

  const handleMaxScoreChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const val = parseInt(e.target.value, 10);
      const nextMax = Math.max(val, currentMinScore);
      onScoreChange([currentMinScore, nextMax]);
    },
    [currentMinScore, onScoreChange]
  );

  // Price handlers with non-linear mapping
  const handleMinPriceSlider = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const norm = parseFloat(e.target.value);
      const price = sliderToPrice(norm, minPrice, maxPrice);
      const nextMin = Math.min(price, currentMaxPrice);
      onPriceChange([nextMin, currentMaxPrice]);
    },
    [currentMaxPrice, minPrice, maxPrice, onPriceChange]
  );

  const handleMaxPriceSlider = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const norm = parseFloat(e.target.value);
      const price = sliderToPrice(norm, minPrice, maxPrice);
      const nextMax = Math.max(price, currentMinPrice);
      onPriceChange([currentMinPrice, nextMax]);
    },
    [currentMinPrice, minPrice, maxPrice, onPriceChange]
  );

  // Score presets
  const scorePresets = [
    { label: 'All', range: [80, 100] as [number, number] },
    { label: '90+ Great', range: [90, 100] as [number, number] },
    { label: '92+ Bloom', range: [92, 100] as [number, number] },
    { label: '95+ Classic', range: [95, 100] as [number, number] },
  ];

  // Price presets
  const pricePresets = [
    { label: 'All', range: [4, 3300] as [number, number] },
    { label: 'Value (<$25)', range: [4, 25] as [number, number] },
    { label: 'Boutique ($25–$60)', range: [25, 60] as [number, number] },
    { label: 'Cellar ($60–$150)', range: [60, 150] as [number, number] },
    { label: 'Icon ($150+)', range: [150, 3300] as [number, number] },
  ];

  const minPriceSliderVal = priceToSlider(currentMinPrice, minPrice, maxPrice);
  const maxPriceSliderVal = priceToSlider(currentMaxPrice, minPrice, maxPrice);

  return (
    <div
      className={cn('space-y-4 text-xs text-[#fdf0d5]', className)}
      onPointerDown={(e) => e.stopPropagation()}
      onWheel={(e) => e.stopPropagation()}
    >
      {/* 1. Score Filter Section */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 font-medium text-[#e5c158]">
            <Award className="h-4 w-4" />
            <span>Review Score</span>
          </div>
          <div className="font-mono text-sm font-semibold text-white">
            {currentMinScore} — {currentMaxScore}{' '}
            <span className="text-[11px] text-[#c0b4c8] font-normal">pts</span>
          </div>
        </div>

        {/* Dual sliders for Score */}
        <div className="space-y-1.5 pt-1">
          <div className="flex items-center gap-2">
            <span className="text-[10px] text-[#a69aa8] w-7">Min</span>
            <input
              type="range"
              min={minScore}
              max={maxScore}
              step={1}
              value={currentMinScore}
              onChange={handleMinScoreChange}
              className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-[#241a2c] accent-[#e5c158]"
            />
            <span className="font-mono text-[11px] w-6 text-right text-gray-300">
              {currentMinScore}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[10px] text-[#a69aa8] w-7">Max</span>
            <input
              type="range"
              min={minScore}
              max={maxScore}
              step={1}
              value={currentMaxScore}
              onChange={handleMaxScoreChange}
              className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-[#241a2c] accent-[#e5c158]"
            />
            <span className="font-mono text-[11px] w-6 text-right text-gray-300">
              {currentMaxScore}
            </span>
          </div>
        </div>

        {/* Score Preset Buttons */}
        <div className="flex flex-wrap gap-1.5 pt-1">
          {scorePresets.map((p) => {
            const isActive =
              currentMinScore === p.range[0] && currentMaxScore === p.range[1];
            return (
              <button
                key={p.label}
                type="button"
                onClick={() => onScoreChange(p.range)}
                className={cn(
                  'rounded-md px-2 py-0.5 text-[10px] font-medium transition',
                  isActive
                    ? 'bg-[#e5c158] text-[#160f1d] shadow-sm font-semibold'
                    : 'bg-[#1e1329] text-[#c0b4c8] hover:bg-[#2e1d3e] hover:text-white border border-white/5'
                )}
              >
                {p.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="border-t border-white/5 my-2" />

      {/* 2. Price Filter Section */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 font-medium text-[#e5c158]">
            <DollarSign className="h-4 w-4" />
            <span>Bottle Price</span>
          </div>
          <div className="font-mono text-sm font-semibold text-white">
            ${currentMinPrice} — ${currentMaxPrice >= 3300 ? '3,300+' : currentMaxPrice}{' '}
            <span className="text-[11px] text-[#c0b4c8] font-normal">USD</span>
          </div>
        </div>

        {/* Dual Non-Linear sliders for Price */}
        <div className="space-y-1.5 pt-1">
          <div className="flex items-center gap-2">
            <span className="text-[10px] text-[#a69aa8] w-7">Min</span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.002}
              value={minPriceSliderVal}
              onChange={handleMinPriceSlider}
              className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-[#241a2c] accent-[#2e8b57]"
            />
            <span className="font-mono text-[11px] w-9 text-right text-gray-300">
              ${currentMinPrice}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[10px] text-[#a69aa8] w-7">Max</span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.002}
              value={maxPriceSliderVal}
              onChange={handleMaxPriceSlider}
              className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-[#241a2c] accent-[#2e8b57]"
            />
            <span className="font-mono text-[11px] w-9 text-right text-gray-300">
              ${currentMaxPrice >= 3300 ? '3.3k' : currentMaxPrice}
            </span>
          </div>
        </div>

        {/* Price Preset Chips */}
        <div className="flex flex-wrap gap-1.5 pt-1">
          {pricePresets.map((p) => {
            const isActive =
              currentMinPrice === p.range[0] && currentMaxPrice === p.range[1];
            return (
              <button
                key={p.label}
                type="button"
                onClick={() => onPriceChange(p.range)}
                className={cn(
                  'rounded-md px-2 py-0.5 text-[10px] font-medium transition',
                  isActive
                    ? 'bg-[#2e8b57] text-white shadow-sm font-semibold'
                    : 'bg-[#1e1329] text-[#c0b4c8] hover:bg-[#2e1d3e] hover:text-white border border-white/5'
                )}
              >
                {p.label}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export default FilterSliders;
