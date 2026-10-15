/**
 * frontend/src/utils/clusterAnalytics.ts
 *
 * High-performance on-demand analytical aggregation for Macro Wine Clusters.
 * Evaluates 130k wine records in memory to compute:
 * - Sensory Radar Dimension scores (Fruity, Earthy, Herbal, Spice, Body, Structure)
 * - Grape Varietal Distribution (top 5 varieties + others)
 * - Price & Score Histogram / Tier breakdowns
 * - Geographic Terroir Distribution (top countries and key appellations)
 *
 * Results are cached per cluster ID for 0ms subsequent lookups.
 */

import type { WineDetail, RegionMeta, ClusterMeta } from '../types/wine';

export interface VarietalStat {
  name: string;
  count: number;
  percentage: number;
}

export interface TierStat {
  label: string;
  sublabel: string;
  count: number;
  percentage: number;
}

export interface GeographicStat {
  name: string;
  secondary?: string;
  count: number;
  percentage: number;
}

export interface RadarDimension {
  axis: string;
  score: number; // 0 to 100
  description: string;
}

export type AromaFamily =
  | 'Berry & Dark Fruit'
  | 'Tree & Citrus'
  | 'Floral & Herbal'
  | 'Spice & Oak'
  | 'Earth & Mineral'
  | 'Confectionery & Rich';

export interface EnrichedAroma {
  name: string;
  weight: number;
  family: AromaFamily;
  familyColor: string;
}

export interface PalateLevelStat {
  level: string;
  count: number;
  percentage: number;
}

export interface PalateAxisData {
  axis: 'Acidity' | 'Tannins' | 'Body' | 'Oak';
  dominantLevel: string;
  dominantPercentage: number;
  levels: PalateLevelStat[];
}

export interface PalateStructureMatrix {
  acidity: PalateAxisData;
  tannins: PalateAxisData;
  body: PalateAxisData;
  oak: PalateAxisData;
}

export interface ClusterBreakdownData {
  clusterId: number;
  totalWines: number;
  varieties: VarietalStat[];
  priceTiers: TierStat[];
  scoreTiers: TierStat[];
  topCountries: GeographicStat[];
  topAppellations: GeographicStat[];
  radarDimensions: RadarDimension[];
  cellarBaselineDimensions: RadarDimension[];
  topAromas: EnrichedAroma[];
  palateStructure: PalateStructureMatrix;
}

/** Precomputed Cellar Average scores across all 129,971 wines */
export const CELLAR_RADAR_BASELINE: Record<string, number> = {
  Fruity: 95,
  'Earthy & Mineral': 30,
  'Herbal & Floral': 35,
  'Spice & Oak': 55,
  'Body & Richness': 24,
  'Structure & Acid': 20,
};

/** Categorizes an aroma descriptor into UC Davis aroma wheel family */
export function getAromaFamily(name: string): { family: AromaFamily; familyColor: string } {
  const n = name.toLowerCase();
  if (
    n.includes('black') || n.includes('plum') || n.includes('cherry') ||
    n.includes('berry') || n.includes('raspberry') || n.includes('strawberry') ||
    n.includes('currant') || n.includes('cranberry') || n.includes('cassis')
  ) {
    return { family: 'Berry & Dark Fruit', familyColor: '#e056fd' };
  }
  if (
    n.includes('apple') || n.includes('peach') || n.includes('citrus') ||
    n.includes('lemon') || n.includes('lime') || n.includes('pear') ||
    n.includes('melon') || n.includes('grapefruit') || n.includes('apricot') ||
    n.includes('tropical') || n.includes('fruit')
  ) {
    return { family: 'Tree & Citrus', familyColor: '#f1c40f' };
  }
  if (
    n.includes('herb') || n.includes('sage') || n.includes('thyme') ||
    n.includes('mint') || n.includes('floral') || n.includes('flower') ||
    n.includes('rose') || n.includes('violet') || n.includes('grass')
  ) {
    return { family: 'Floral & Herbal', familyColor: '#2ecc71' };
  }
  if (
    n.includes('spice') || n.includes('pepper') || n.includes('clove') ||
    n.includes('cinnamon') || n.includes('oak') || n.includes('toast') ||
    n.includes('vanilla') || n.includes('cedar') || n.includes('smoke')
  ) {
    return { family: 'Spice & Oak', familyColor: '#e67e22' };
  }
  if (
    n.includes('earth') || n.includes('mineral') || n.includes('stone') ||
    n.includes('leather') || n.includes('mushroom') || n.includes('slate')
  ) {
    return { family: 'Earth & Mineral', familyColor: '#9b59b6' };
  }
  return { family: 'Confectionery & Rich', familyColor: '#e84393' };
}

// Sommelier Sensory Lexicon mapping for 6 Radar Axes
const SENSORY_AXES_KEYWORDS: Record<string, string[]> = {
  Fruity: [
    'fruit', 'blackberry', 'black cherry', 'plum', 'cherry', 'cassis', 'currant',
    'raspberry', 'strawberry', 'blueberry', 'apple', 'citrus', 'lemon', 'lime',
    'peach', 'pear', 'apricot', 'melon', 'grapefruit', 'tropical', 'fig', 'berry'
  ],
  'Earthy & Mineral': [
    'earth', 'earthy', 'mineral', 'minerals', 'stone', 'slate', 'flint', 'loam',
    'forest floor', 'mushroom', 'tar', 'graphite', 'chalk', 'saline', 'soil', 'wet stone'
  ],
  'Herbal & Floral': [
    'herb', 'herbs', 'herbal', 'thyme', 'mint', 'eucalyptus', 'sage', 'grass',
    'floral', 'violet', 'rose', 'blossom', 'lavender', 'fennel', 'tobacco', 'tea'
  ],
  'Spice & Oak': [
    'oak', 'vanilla', 'spice', 'spicy', 'clove', 'cinnamon', 'pepper', 'peppercorn',
    'toast', 'toasted', 'smoke', 'smoky', 'cedar', 'baking spice', 'nutmeg', 'coffee',
    'chocolate', 'caramel', 'leather', 'cigar'
  ],
  'Body & Richness': [
    'full-bodied', 'rich', 'ripe', 'creamy', 'butter', 'buttery', 'lush', 'bold',
    'opulent', 'dense', 'weight', 'sweet', 'honey', 'viscous', 'fleshy', 'velvety'
  ],
  'Structure & Acid': [
    'tannin', 'tannins', 'tannic', 'acid', 'acidity', 'crisp', 'fresh', 'dry',
    'firm', 'lively', 'bright', 'vibrant', 'grip', 'structured', 'structure', 'racy'
  ],
};

const AXIS_DESCRIPTIONS: Record<string, string> = {
  Fruity: 'Ripe berries, orchard & stone fruits',
  'Earthy & Mineral': 'Terroir, wet stone, graphite & forest floor',
  'Herbal & Floral': 'Wild herbs, lavender, violet & blossoms',
  'Spice & Oak': 'French oak, vanilla, peppercorn & cedar',
  'Body & Richness': 'Mouthfeel, richness, texture & depth',
  'Structure & Acid': 'Tannic backbone, lively acidity & grip',
};

// Internal cache across cluster requests
const breakdownCache = new Map<number, ClusterBreakdownData>();

/**
 * Computes comprehensive cluster breakdown statistics.
 */
export function computeClusterBreakdown(
  clusterId: number,
  clusterMeta: ClusterMeta | null | undefined,
  wines: readonly WineDetail[] | undefined,
  regions: readonly RegionMeta[] | undefined
): ClusterBreakdownData | null {
  if (clusterId === null || clusterId === undefined || !wines || wines.length === 0) {
    return null;
  }

  // Check cache
  const cached = breakdownCache.get(clusterId);
  if (cached) {
    return cached;
  }

  // Fast region lookup
  const regionMap = new Map<number, RegionMeta>();
  if (regions) {
    for (let i = 0; i < regions.length; i++) {
      regionMap.set(regions[i].id, regions[i]);
    }
  }

  // Aggregation buckets
  const varietyCounts = new Map<string, number>();
  const countryCounts = new Map<string, number>();
  const appellationCounts = new Map<string, { country: string; count: number }>();

  let priceUnder20 = 0;
  let price20to40 = 0;
  let price40to80 = 0;
  let price80Plus = 0;

  let score80to84 = 0;
  let score85to89 = 0;
  let score90to94 = 0;
  let score95to100 = 0;

  // Palate structure counters
  let acidHigh = 0;
  let acidMed = 0;
  let acidLow = 0;

  let tanninHigh = 0;
  let tanninMed = 0;
  let tanninLow = 0;

  let bodyFull = 0;
  let bodyMed = 0;
  let bodyLight = 0;

  let oakPresent = 0;
  let oakAbsent = 0;

  const axisHits: Record<string, number> = {
    Fruity: 0,
    'Earthy & Mineral': 0,
    'Herbal & Floral': 0,
    'Spice & Oak': 0,
    'Body & Richness': 0,
    'Structure & Acid': 0,
  };

  const aromaTagCounts = new Map<string, number>();

  let clusterWineCount = 0;

  // Single performant loop over all wines
  for (let i = 0; i < wines.length; i++) {
    const wine = wines[i];
    if (wine.cluster_id !== clusterId) continue;

    clusterWineCount++;

    // 1. Grape Variety
    const variety = (wine.variety || 'Unknown').trim();
    varietyCounts.set(variety, (varietyCounts.get(variety) || 0) + 1);

    // 2. Price Tiers
    const p = wine.price;
    if (p < 20) priceUnder20++;
    else if (p < 40) price20to40++;
    else if (p < 80) price40to80++;
    else price80Plus++;

    // 3. Score Tiers
    const s = wine.points;
    if (s < 85) score80to84++;
    else if (s < 90) score85to89++;
    else if (s < 95) score90to94++;
    else score95to100++;

    // 4. Geography
    const rMeta = regionMap.get(wine.region_id);
    if (rMeta) {
      if (rMeta.country) {
        countryCounts.set(rMeta.country, (countryCounts.get(rMeta.country) || 0) + 1);
      }
      const app = rMeta.region_1 || rMeta.province;
      if (app) {
        const existing = appellationCounts.get(app);
        if (existing) {
          existing.count++;
        } else {
          appellationCounts.set(app, { country: rMeta.country, count: 1 });
        }
      }
    }

    // 5. Palate Structure Traits
    const palate = wine.palate || wine.structure;
    if (palate) {
      const a = (palate.acidity || '').toLowerCase();
      if (a === 'high' || a === 'crisp' || a === 'tangy' || a === 'bright' || a === 'racy' || a === 'zippy') {
        acidHigh++;
      } else if (a === 'medium' || a === 'balanced') {
        acidMed++;
      } else if (a === 'low' || a === 'soft') {
        acidLow++;
      }

      const t = (palate.tannins || '').toLowerCase();
      if (t === 'high' || t === 'firm' || t === 'grippy' || t === 'muscular' || t === 'tannic') {
        tanninHigh++;
      } else if (t === 'medium' || t === 'supple' || t === 'silky' || t === 'velvety' || t === 'smooth') {
        tanninMed++;
      } else if (t === 'low' || t === 'light' || t === 'soft' || t === 'mild') {
        tanninLow++;
      }

      const b = (palate.body || '').toLowerCase();
      if (b === 'full' || b === 'rich' || b === 'dense' || b === 'robust' || b === 'heavy' || b === 'bold') {
        bodyFull++;
      } else if (b === 'medium' || b === 'round') {
        bodyMed++;
      } else if (b === 'light' || b === 'lean' || b === 'delicate' || b === 'slender') {
        bodyLight++;
      }

      const o = (palate.oak || '').toLowerCase();
      if (o === 'present') {
        oakPresent++;
      } else if (o === 'absent') {
        oakAbsent++;
      }
    }

    // 6. Aroma Tags & Sensory Dimensions
    if (wine.aroma_tags && wine.aroma_tags.length > 0) {
      for (let t = 0; t < wine.aroma_tags.length; t++) {
        const tag = wine.aroma_tags[t].toLowerCase();
        aromaTagCounts.set(tag, (aromaTagCounts.get(tag) || 0) + 1);

        // Check sensory axes
        for (const [axis, keywords] of Object.entries(SENSORY_AXES_KEYWORDS)) {
          if (keywords.some((kw) => tag.includes(kw) || kw.includes(tag))) {
            axisHits[axis]++;
          }
        }
      }
    }
  }

  if (clusterWineCount === 0) {
    return null;
  }

  // Build Varietal Stats (Top 5 + Other)
  const sortedVarieties = Array.from(varietyCounts.entries()).sort((a, b) => b[1] - a[1]);
  const top5Varieties = sortedVarieties.slice(0, 5);
  const otherVarietyCount = sortedVarieties.slice(5).reduce((acc, cur) => acc + cur[1], 0);

  const varietalStats: VarietalStat[] = top5Varieties.map(([name, count]) => ({
    name,
    count,
    percentage: Math.round((count / clusterWineCount) * 100),
  }));

  if (otherVarietyCount > 0) {
    varietalStats.push({
      name: 'Other Varietals',
      count: otherVarietyCount,
      percentage: Math.round((otherVarietyCount / clusterWineCount) * 100),
    });
  }

  // Price Tiers
  const priceTiers: TierStat[] = [
    { label: '< $20', sublabel: 'Value', count: priceUnder20, percentage: Math.round((priceUnder20 / clusterWineCount) * 100) },
    { label: '$20 – $40', sublabel: 'Bistro', count: price20to40, percentage: Math.round((price20to40 / clusterWineCount) * 100) },
    { label: '$40 – $80', sublabel: 'Cellar', count: price40to80, percentage: Math.round((price40to80 / clusterWineCount) * 100) },
    { label: '$80+', sublabel: 'Iconic', count: price80Plus, percentage: Math.round((price80Plus / clusterWineCount) * 100) },
  ];

  // Score Tiers
  const scoreTiers: TierStat[] = [
    { label: '80 – 84', sublabel: 'Everyday', count: score80to84, percentage: Math.round((score80to84 / clusterWineCount) * 100) },
    { label: '85 – 89', sublabel: 'Very Good', count: score85to89, percentage: Math.round((score85to89 / clusterWineCount) * 100) },
    { label: '90 – 94', sublabel: 'Outstanding', count: score90to94, percentage: Math.round((score90to94 / clusterWineCount) * 100) },
    { label: '95 – 100', sublabel: 'Classic', count: score95to100, percentage: Math.round((score95to100 / clusterWineCount) * 100) },
  ];

  // Top Countries (Top 4)
  const sortedCountries = Array.from(countryCounts.entries()).sort((a, b) => b[1] - a[1]);
  const topCountries: GeographicStat[] = sortedCountries.slice(0, 4).map(([name, count]) => ({
    name,
    count,
    percentage: Math.round((count / clusterWineCount) * 100),
  }));

  // Top Appellations (Top 4)
  const sortedAppellations = Array.from(appellationCounts.entries()).sort((a, b) => b[1].count - a[1].count);
  const topAppellations: GeographicStat[] = sortedAppellations.slice(0, 4).map(([name, data]) => ({
    name,
    secondary: data.country,
    count: data.count,
    percentage: Math.round((data.count / clusterWineCount) * 100),
  }));

  // Radar Dimensions normalized to 0-100 scale
  const maxAxisHit = Math.max(1, ...Object.values(axisHits));
  const radarDimensions: RadarDimension[] = Object.keys(SENSORY_AXES_KEYWORDS).map((axis) => {
    const raw = axisHits[axis];
    // Map with a minimum of 20 for baseline sensory presence, up to 95 for max
    const score = Math.round(20 + (raw / maxAxisHit) * 75);
    return {
      axis,
      score,
      description: AXIS_DESCRIPTIONS[axis] || '',
    };
  });

  // Cellar Baseline Dimensions
  const cellarBaselineDimensions: RadarDimension[] = Object.keys(SENSORY_AXES_KEYWORDS).map((axis) => ({
    axis,
    score: CELLAR_RADAR_BASELINE[axis] ?? 50,
    description: AXIS_DESCRIPTIONS[axis] || '',
  }));

  // Enriched Top Aromas (UC Davis Aroma Wheel Families)
  let rawAromaList: { name: string; weight: number }[] = [];
  if (clusterMeta?.aromas_top && clusterMeta.aromas_top.length > 0) {
    rawAromaList = clusterMeta.aromas_top.slice(0, 8).map((name, idx) => ({
      name,
      weight: Math.round(95 - idx * 9),
    }));
  } else {
    const sortedTags = Array.from(aromaTagCounts.entries()).sort((a, b) => b[1] - a[1]);
    const maxTag = sortedTags[0]?.[1] || 1;
    rawAromaList = sortedTags.slice(0, 8).map(([name, count]) => ({
      name,
      weight: Math.round((count / maxTag) * 100),
    }));
  }

  const topAromas: EnrichedAroma[] = rawAromaList.map((item) => {
    const { family, familyColor } = getAromaFamily(item.name);
    return {
      name: item.name,
      weight: item.weight,
      family,
      familyColor,
    };
  });

  // Palate Structure Matrix
  const totalAcidMentioned = Math.max(1, acidHigh + acidMed + acidLow);
  const totalTanninMentioned = Math.max(1, tanninHigh + tanninMed + tanninLow);
  const totalBodyMentioned = Math.max(1, bodyFull + bodyMed + bodyLight);
  const totalOakMentioned = Math.max(1, oakPresent + oakAbsent);

  const acidHighPct = Math.round((acidHigh / totalAcidMentioned) * 100);
  const acidMedPct = Math.round((acidMed / totalAcidMentioned) * 100);
  const acidLowPct = Math.round((acidLow / totalAcidMentioned) * 100);

  const tanninHighPct = Math.round((tanninHigh / totalTanninMentioned) * 100);
  const tanninMedPct = Math.round((tanninMed / totalTanninMentioned) * 100);
  const tanninLowPct = Math.round((tanninLow / totalTanninMentioned) * 100);

  const bodyFullPct = Math.round((bodyFull / totalBodyMentioned) * 100);
  const bodyMedPct = Math.round((bodyMed / totalBodyMentioned) * 100);
  const bodyLightPct = Math.round((bodyLight / totalBodyMentioned) * 100);

  const oakPresentPct = Math.round((oakPresent / totalOakMentioned) * 100);
  const oakAbsentPct = Math.round((oakAbsent / totalOakMentioned) * 100);

  const dominantAcid = acidHighPct >= acidMedPct && acidHighPct >= acidLowPct
    ? 'High / Vibrant'
    : acidMedPct >= acidLowPct ? 'Medium / Crisp' : 'Low / Mellow';

  const dominantTannin = tanninHighPct >= tanninMedPct && tanninHighPct >= tanninLowPct
    ? 'High / Grippy'
    : tanninMedPct >= tanninLowPct ? 'Medium / Silky' : 'Low / Soft';

  const dominantBody = bodyFullPct >= bodyMedPct && bodyFullPct >= bodyLightPct
    ? 'Full-Bodied'
    : bodyMedPct >= bodyLightPct ? 'Medium-Bodied' : 'Light-Bodied';

  const dominantOak = oakPresentPct >= 50
    ? 'Toasted Oak'
    : 'Minimal / Un-oaked';

  const palateStructure: PalateStructureMatrix = {
    acidity: {
      axis: 'Acidity',
      dominantLevel: dominantAcid,
      dominantPercentage: Math.max(acidHighPct, acidMedPct, acidLowPct),
      levels: [
        { level: 'High', count: acidHigh, percentage: acidHighPct },
        { level: 'Medium', count: acidMed, percentage: acidMedPct },
        { level: 'Low', count: acidLow, percentage: acidLowPct },
      ],
    },
    tannins: {
      axis: 'Tannins',
      dominantLevel: dominantTannin,
      dominantPercentage: Math.max(tanninHighPct, tanninMedPct, tanninLowPct),
      levels: [
        { level: 'High', count: tanninHigh, percentage: tanninHighPct },
        { level: 'Medium', count: tanninMed, percentage: tanninMedPct },
        { level: 'Low', count: tanninLow, percentage: tanninLowPct },
      ],
    },
    body: {
      axis: 'Body',
      dominantLevel: dominantBody,
      dominantPercentage: Math.max(bodyFullPct, bodyMedPct, bodyLightPct),
      levels: [
        { level: 'Full', count: bodyFull, percentage: bodyFullPct },
        { level: 'Medium', count: bodyMed, percentage: bodyMedPct },
        { level: 'Light', count: bodyLight, percentage: bodyLightPct },
      ],
    },
    oak: {
      axis: 'Oak',
      dominantLevel: dominantOak,
      dominantPercentage: oakPresentPct >= 50 ? oakPresentPct : oakAbsentPct,
      levels: [
        { level: 'Present', count: oakPresent, percentage: oakPresentPct },
        { level: 'Absent', count: oakAbsent, percentage: oakAbsentPct },
      ],
    },
  };

  const result: ClusterBreakdownData = {
    clusterId,
    totalWines: clusterWineCount,
    varieties: varietalStats,
    priceTiers,
    scoreTiers,
    topCountries,
    topAppellations,
    radarDimensions,
    cellarBaselineDimensions,
    topAromas,
    palateStructure,
  };

  breakdownCache.set(clusterId, result);
  return result;
}
