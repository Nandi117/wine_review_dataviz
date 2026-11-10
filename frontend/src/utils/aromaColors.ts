/**
 * frontend/src/utils/aromaColors.ts
 *
 * Sensory Sommelier Aroma & Scent Color Palette Resolver.
 * Maps wine clusters and individual aroma descriptors directly to colors reflecting
 * the physical scents, flavors, and grape variety profiles inside them.
 *
 * Grounded in the UC Davis Wine Aroma Wheel and sommelier chromatic taxonomy:
 * - Dark Fruit & Cassis: Deep Midnight Cassis / Royal Blackberry Ruby (#4A0E17)
 * - Ripe Plum & Velvet Bordeaux: Dark Plum Ruby (#722F37)
 * - Fresh Red Berry & Raspberry: Vibrant Ruby Garnet (#B22222)
 * - Silky Red Cherry & Botanical Rose: Elegant Silky Crimson (#8B1E3F)
 * - Exotic Spice & Dark Cocoa: Dark Spiced Cocoa / Plum Violet (#581845)
 * - Earth, Leather & Toasted Oak: Earthy Brick Terracotta / Savory Leather Red (#9C413D)
 * - Oaked Vanilla & Brioche: Warm Toasted Honey Gold / Brioche Amber (#D9822B)
 * - Golden Oak & Sweet Spices: Rich Golden Oak / Tawny Amber (#C68B59)
 * - Orchard Fruit & Stone Fruit: Luminous Golden Orchard / Ripe Peach Straw (#E5C158)
 * - Crisp Citrus & Flinty Mineral: Electric Lime-Straw / Mineral Green-Gold (#8FB339)
 */

import type { ClusterMeta } from '../types/wine';

/**
 * Authoritative Sommelier Palette indexed by Cluster ID.
 * Directly reflects the key aromas, dominant varieties, and scents stored in wine_meta.json:
 *
 * Cluster 0: Plum, Cherry & Grippy Tannins (Red Blend) -> Deep Plum Ruby
 * Cluster 1: Vanilla, Toast & Grippy Tannins (Chardonnay) -> Warm Toasted Brioche Amber Gold
 * Cluster 2: Vanilla, Oak & Grippy Tannins (Chardonnay) -> Rich Golden Oak / Tawny Amber
 * Cluster 3: Cherry, Raspberry & Strawberry (Pinot Noir) -> Vibrant Red Berry Ruby Garnet
 * Cluster 4: Apple, Peach & Bright Acidity (Chardonnay/White) -> Luminous Golden Orchard & Peach
 * Cluster 5: Spice, Cocoa & Dark Blackberry (Syrah/Red) -> Dark Spiced Cocoa / Plum Violet
 * Cluster 6: Cherry, Earth, Leather & Toasted Oak (Tempranillo/Sangiovese) -> Earthy Terracotta Brick
 * Cluster 7: Citrus, Apple, Lime & Mineral (Riesling/Sauvignon) -> Crisp Lime-Straw Mineral Green-Gold
 * Cluster 8: Blackberry, Cassis & Dark Chocolate (Cabernet) -> Midnight Cassis / Blackberry Ruby
 * Cluster 9: Silky Cherry, Wild Herbs & Delicate Spice (Pinot Noir) -> Silky Rose Crimson Garnet
 */
export const SOMMELIER_PALETTE: readonly string[] = [
  '#722F37', // Cluster 0: Ripe Dark Plum, Black Cherry & Warm Vanilla (Plum Ruby)
  '#D9822B', // Cluster 1: Warm Toasted Brioche, Vanilla Bean & Baked Apple (Toasted Amber)
  '#C68B59', // Cluster 2: Rich Golden Oak, Sweet Baking Spices & Creamy Vanilla (Golden Oak)
  '#B22222', // Cluster 3: Fresh Wild Raspberry, Ripe Strawberry & Tart Cherry (Vibrant Ruby)
  '#E5C158', // Cluster 4: Crisp Orchard Apple, Ripe Peach & Honeydew Melon (Orchard Gold)
  '#581845', // Cluster 5: Exotic Baking Spice, Dark Cocoa & Crushed Blackberry (Spiced Cocoa Violet)
  '#9C413D', // Cluster 6: Savory Earth, Aged Leather, Cracked Pepper & Toasted Oak (Terracotta Brick)
  '#8FB339', // Cluster 7: Crisp Meyer Lemon, Key Lime Zest & Flinty Mineral (Lime-Straw Mineral)
  '#4A0E17', // Cluster 8: Midnight Cassis, Wild Blackberry & Dark Chocolate (Deep Cassis Ruby)
  '#8B1E3F', // Cluster 9: Silky Red Cherry, Fresh Garden Herbs & Sweet Spice (Silky Crimson Rose)
  // Extended fallback palette for dynamic k > 10:
  '#6B2D5C', // 10: Vintage Blend Violet / Black Fig
  '#70C1B3', // 11: Coastal Saline / Oyster Shell Mineral
  '#F48B94', // 12: Provencal Rosé / Fresh Wild Strawberry
  '#A0522D', // 13: Earthy Nebbiolo / Dried Rose & Tobacco
  '#DDA0DD', // 14: Viognier Lilac / White Floral Blossom
  '#800000', // 15: Zinfandel Maroon / Bramble Jam
  '#DAA520', // 16: Golden Semillon / Honeyed Wax
  '#483D8B', // 17: Barossa Shiraz / Blueberry Pepper
  '#BC8F8F', // 18: Blush Pinot Grigio / Honeydew & White Peach
  '#8B4513', // 19: French Oak Cask / Dark Roasted Espresso
] as const;

/** Alias for cluster boundary spheres */
export const SOMMELIER_CLUSTER_COLORS: readonly string[] = SOMMELIER_PALETTE;

/**
 * Resolves the evocative aroma and flavor color for any wine cluster.
 * Analyzes the key stored aromas (aromas_top), dominant variety, and classification type.
 *
 * @param cluster Cluster metadata or minimal cluster descriptor
 * @returns Hex color string matching the sensory profile
 */
export function getClusterAromaColor(
  cluster?: Partial<ClusterMeta> | null
): string {
  if (!cluster) {
    return SOMMELIER_PALETTE[0];
  }

  // If cluster already has an explicit color set in metadata, use it
  if (cluster.color && typeof cluster.color === 'string' && cluster.color.startsWith('#')) {
    return cluster.color;
  }

  const id = typeof cluster.id === 'number' && Number.isFinite(cluster.id) ? cluster.id : 0;
  const aromas = (cluster.aromas_top || []).map((a) => a.toLowerCase().trim());
  const variety = (cluster.grape_variety_dominant || '').toLowerCase().trim();
  const dominantType = (cluster.dominant_type || '').toLowerCase().trim();

  // If no aromas are provided, fallback to the precomputed indexed palette
  if (aromas.length === 0) {
    return SOMMELIER_PALETTE[Math.abs(id) % SOMMELIER_PALETTE.length];
  }

  const isRedVar = [
    'cabernet', 'pinot noir', 'merlot', 'syrah', 'shiraz', 'sangiovese',
    'nebbiolo', 'tempranillo', 'malbec', 'zinfandel', 'grenache', 'red blend',
    'bordeaux', 'barbera', 'gamay', 'mourvedre', 'carmenere', 'tannat'
  ].some((r) => variety.includes(r));

  const isWhiteVar = [
    'chardonnay', 'sauvignon blanc', 'riesling', 'pinot grigio', 'pinot gris',
    'chenin blanc', 'viognier', 'gewurztraminer', 'white blend', 'gruner',
    'albarino', 'glera', 'semillon', 'cortese', 'trebbiano', 'garganega'
  ].some((w) => variety.includes(w));

  const top1 = aromas[0] || '';
  const top2 = aromas[1] || '';
  const top12 = `${top1} ${top2}`;

  // Count aroma family presence
  const citrusMineral = aromas.filter((a) =>
    ['citrus', 'lemon', 'lime', 'grapefruit', 'mineral', 'flint', 'slate', 'saline', 'green apple'].some((k) => a.includes(k))
  ).length;

  const orchard = aromas.filter((a) =>
    ['apple', 'peach', 'pear', 'melon', 'apricot', 'stone fruit', 'nectarine'].some((k) => a.includes(k))
  ).length;

  const oakVanilla = aromas.filter((a) =>
    ['vanilla', 'toast', 'brioche', 'butter', 'caramel', 'oak', 'cedar'].some((k) => a.includes(k))
  ).length;

  const earthLeather = aromas.filter((a) =>
    ['earth', 'leather', 'tobacco', 'forest floor', 'mushroom', 'soil', 'graphite', 'cigar'].some((k) => a.includes(k))
  ).length;

  const spice = aromas.filter((a) =>
    ['spice', 'pepper', 'chocolate', 'cocoa', 'clove', 'cinnamon', 'anise'].some((k) => a.includes(k))
  ).length;

  // 1. Crisp Citrus & Mineral Whites (Lemon, Lime, Crisp Mineral)
  if ((citrusMineral >= 3 || ['citrus', 'lemon', 'lime', 'mineral'].some((k) => top12.includes(k))) && !isRedVar) {
    return '#8FB339'; // Crisp Lime-Straw / Electric Mineral Green-Gold
  }

  // 2. Tree Fruit & Orchard Whites (Apple, Peach, Pear, Melon)
  if ((orchard >= 3 || ['apple', 'peach', 'pear', 'melon'].some((k) => top12.includes(k))) && !isRedVar && oakVanilla < 2) {
    return '#E5C158'; // Golden Orchard Apple / Ripe Peach Straw
  }

  // 3. Toasted Brioche & Vanilla Oak Whites (Oaked Chardonnay)
  if ((oakVanilla >= 2 || ['vanilla', 'toast', 'oak'].some((k) => top12.includes(k))) && (isWhiteVar || dominantType.includes('white') || !isRedVar)) {
    if (top12.includes('toast') || top12.includes('brioche')) {
      return '#D9822B'; // Warm Toasted Honey Gold / Brioche
    }
    return '#C68B59'; // Rich Golden Oak / Tawny Amber
  }

  // 4. Deep Cassis & Midnight Blackberry (Cabernet Sauvignon / Dark Bordeaux)
  if (['blackberry', 'cassis', 'black currant', 'black fruit', 'black'].some((k) => top12.includes(k))) {
    return '#4A0E17'; // Deep Cassis & Midnight Blackberry Ruby
  }

  // 5. Dark Plum & Velvet Bordeaux (Red Blend / Dark Plum)
  if (top12.includes('plum')) {
    return '#722F37'; // Deep Plum Bordeaux / Velvet Plum Ruby
  }

  // 6. Fresh Red Berry / Raspberry / Strawberry (Pinot Noir)
  if (['raspberry', 'strawberry', 'cranberry'].some((k) => top12.includes(k))) {
    return '#B22222'; // Vibrant Ruby / Raspberry Garnet
  }

  // 7. Earth, Leather, Tobacco & Toasted Oak (Tempranillo / Sangiovese / Rioja)
  if (earthLeather >= 2 || ['earth', 'leather', 'tobacco'].some((k) => aromas.slice(0, 6).some((a) => a.includes(k)))) {
    return '#9C413D'; // Earthy Brick Terracotta / Savory Leather Red
  }

  // 8. Dark Spiced Cocoa, Peppercorn & Cherry (Syrah / Rhône Red)
  if ((spice >= 2 || ['spice', 'chocolate', 'pepper'].some((k) => top12.includes(k))) && aromas.some((a) => ['blackberry', 'chocolate', 'dark', 'plum'].some((k) => a.includes(k)))) {
    return '#581845'; // Dark Spiced Cocoa / Black Plum Violet
  }

  // 9. Silky Red Cherry & Delicate Herbs/Spice
  if (top12.includes('cherry') && aromas.some((a) => ['herb', 'spice', 'berry'].some((k) => a.includes(k)))) {
    return '#8B1E3F'; // Elegant Silky Crimson Garnet
  }

  // Fallback to indexed palette
  return SOMMELIER_PALETTE[Math.abs(id) % SOMMELIER_PALETTE.length];
}

/**
 * Returns an individual sensory color badge for a specific aroma descriptor.
 * Used for badges and tags in UI drawers.
 */
export function getAromaDescriptorColor(aroma: string): string {
  const a = aroma.toLowerCase().trim();
  if (['blackberry', 'cassis', 'black currant', 'plum', 'dark fruit', 'blueberry', 'boysenberry', 'black'].some((k) => a.includes(k))) {
    return '#4A0E17';
  }
  if (['cherry', 'raspberry', 'strawberry', 'cranberry', 'red currant', 'red fruit'].some((k) => a.includes(k))) {
    return '#B22222';
  }
  if (['citrus', 'lemon', 'lime', 'grapefruit', 'green apple', 'mineral', 'flint', 'slate', 'saline'].some((k) => a.includes(k))) {
    return '#8FB339';
  }
  if (['apple', 'peach', 'pear', 'melon', 'apricot', 'stone fruit', 'tropical', 'pineapple', 'mango'].some((k) => a.includes(k))) {
    return '#E5C158';
  }
  if (['vanilla', 'toast', 'oak', 'brioche', 'butter', 'caramel', 'cedar', 'smoke'].some((k) => a.includes(k))) {
    return '#D9822B';
  }
  if (['earth', 'leather', 'tobacco', 'forest floor', 'mushroom', 'soil', 'truffle'].some((k) => a.includes(k))) {
    return '#9C413D';
  }
  if (['spice', 'pepper', 'chocolate', 'clove', 'cinnamon', 'anise', 'cocoa'].some((k) => a.includes(k))) {
    return '#722F37';
  }
  if (['floral', 'flower', 'rose', 'violet', 'lavender', 'herb', 'mint', 'grass'].some((k) => a.includes(k))) {
    return '#4A7C59';
  }
  return '#C68B59';
}
