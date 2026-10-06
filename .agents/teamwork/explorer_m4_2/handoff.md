# Handoff Report: Explorer M4 2 — Dashboard Controls, GPU Filtering & Sensory Twin Drawer

**Milestone**: M4 (Interactive UI, Filtering & Sensory Twins)  
**Agent**: Explorer M4 2 (`teamwork_preview_explorer`)  
**Working Directory**: `c:\wine_review_dataviz\.agents\teamwork\explorer_m4_2\`  
**Date**: 2026-10-06  
**Type**: Hard Handoff (Investigation Complete & Architectural Blueprint Delivered)  

---

## 1. Observation

1. **Frontend Package Dependencies (`frontend/package.json`)**:
   - `package.json` lines 12–23:
     ```json
     "dependencies": {
       "@react-three/drei": "^10.7.9",
       "@react-three/fiber": "^9.8.1",
       "@react-three/postprocessing": "^3.1.3",
       "clsx": "^2.1.1",
       "lucide-react": "^1.52.0",
       "react": "^19.2.8",
       "react-dom": "^19.2.8",
       "tailwind-merge": "^3.7.0",
       "three": "^0.186.1",
       "three-mesh-bvh": "^0.9.15"
     }
     ```
   - Notice: `clsx`, `tailwind-merge`, and `lucide-react` are installed. `@radix-ui/*` packages are not present in `dependencies`. Tailwind CSS v4 (`@tailwindcss/vite` v4.3.3) is active. Standard shadcn/ui component patterns can be implemented cleanly using accessible Tailwind markup with `clsx` + `tailwind-merge` (`cn` utility), or lightweight native HTML5/CSS primitives.
   - Verification command `npm run build` exits with code 0 (2,458 modules transformed, zero TypeScript errors).

2. **Vertex Shader Uniforms in `frontend/src/components/canvas/InstancedWines.tsx`**:
   - Uniform container in `uniformsRef` (lines 224–232):
     ```typescript
     const uniformsRef = useRef({
       uScoreRange: { value: new THREE.Vector2(80.0, 100.0) },
       uPriceRange: { value: new THREE.Vector2(0.0, 3300.0) },
       uFilterCluster: { value: -1.0 },
       uFilterRegion: { value: -1.0 },
       uBaseScale: { value: 1.0 },
       uHoveredIndex: { value: -1.0 },
       uNeighborIndices: { value: [-1.0, -1.0, -1.0, -1.0, -1.0] },
     });
     ```
   - Shader injection in vertex shader (lines 279–286, 311–328):
     ```glsl
     uniform vec2 uScoreRange;
     uniform vec2 uPriceRange;
     uniform float uFilterCluster;
     uniform float uFilterRegion;
     uniform float uBaseScale;
     uniform float uHoveredIndex;
     uniform float uNeighborIndices[5];
     ...
     // GPU Uniform Filtering Check
     bool isVisible = (aScore >= uScoreRange.x && aScore <= uScoreRange.y) &&
                      (aPrice >= uPriceRange.x && aPrice <= uPriceRange.y) &&
                      (uFilterCluster < -0.5 || abs(aCluster - uFilterCluster) < 0.5) &&
                      (uFilterRegion < -0.5 || abs(aRegion - uFilterRegion) < 0.5);

     float scaleFactor = isVisible ? uBaseScale : 0.0;
     ...
     transformed *= scaleFactor;
     ```
   - Uniform mutation without shader recompilation (lines 364–388):
     ```typescript
     u.uScoreRange.value.set(filterState.scoreRange[0], filterState.scoreRange[1]);
     u.uPriceRange.value.set(filterState.priceRange[0], filterState.priceRange[1]);
     u.uFilterCluster.value = filterState.selectedCluster ?? -1.0;
     u.uFilterRegion.value = filterState.selectedRegion ?? -1.0;
     ```
   - Synchronized CPU visibility check for pointer events (lines 428–436):
     ```typescript
     const visible = isInstanceVisible(
       id,
       dataset.scores,
       dataset.prices,
       clusterIds,
       regionIds,
       filterState
     );
     ```

3. **Existing Test Suite Contract on Uniforms (`tests/test_m3_webgl_buffers_and_shaders.py`)**:
   - Lines 16–17 & 176–195: Emulates and strictly tests `uScoreRange` (tuple), `uPriceRange` (tuple), `uFilterCluster` (float), and `uFilterRegion` (float).
   - Verifies that 129,971 wines are visible under `(80.0, 100.0)` and `(0.0, 3300.0)`, and exactly 22,276 wines are visible under `(92.0, 100.0)` with all others collapsed to `scaleFactor = 0.0`.
   - Running `python -m pytest` executes 147 passed tests in 9.50s.

4. **Companion JSON Metadata & Binary Neighbor Arrays**:
   - `frontend/public/wine_meta.json` (62.8 MB, validated by `frontend/scripts/test_metadata_crossval.ts`):
     - `clusters` (length 10): each has `id`, `name`, `title`, `grape_variety_dominant`, `dominant_type`, `aromas_top` (array of strings), `avg_points`, `avg_price`, `count`.
     - `regions` (length 1,614): each has `id`, `country`, `province`, `region_1`.
     - `wines` (length 129,971): each has `id`, `title`, `winery`, `variety`, `points`, `price`, `cluster_id`, `region_id`, `description`, `aroma_tags` (array of strings).
   - Binary neighbor buffer (`wine_data.bin`):
     - Offset: `64 + 24 * N`, 4-byte aligned `Uint32Array`.
     - Top-5 nearest neighbors for wine $i$: indices at offsets `i * 5 + 0` through `i * 5 + 4`.
     - Graph invariants verified in `tests/test_neighbors.py`: strictly 0 self-loops ($n_{i,m} \neq i$) and strictly 5 distinct neighbors per record.

5. **Budget Dupe Test Contract (`tests/test_neighbors.py`)**:
   - Lines 172–191 (`test_cheaper_sensory_twin_lookup`):
     - For an expensive wine, queries its top-5 neighbors from `neighbors[expensive_idx]`.
     - Identifies cheaper sensory twins where `prices[neighbor_idx] < current_price`.
   - Dispatch requirement: Highlights "Budget Dupes" where `score >= current_wine.score && price < current_wine.price`.

---

## 2. Logic Chain

1. **Vertex Shader Uniform Interface (Feature 18)**:
   - The dispatch mentions uniform names `uMinScore`, `uMaxScore`, `uMinPrice`, `uMaxPrice`, `uSelectedRegion`, `uSelectedCluster`.
   - However, `InstancedWines.tsx` currently packs ranges into `vec2 uScoreRange` ($x = \text{min}, y = \text{max}$) and `vec2 uPriceRange` ($x = \text{min}, y = \text{max}$), with `uFilterCluster` and `uFilterRegion`.
   - `test_m3_webgl_buffers_and_shaders.py` (authoritative test suite) and `frontend/scripts/test_m3_webgl_shader_stress.ts` directly assert the mathematical behavior of `uScoreRange` and `uPriceRange`.
   - Vector packing in GLSL (`vec2`) is strictly superior for GPU hardware register allocation (uses 2 uniform registers instead of 4 separate uniform slots).
   - Furthermore, `uniformsRef.current` allows instantaneous scalar or vector mutation in $<0.01\text{ ms}$ with zero shader re-compilation and zero vertex buffer memory transfers.
   - When a node fails the filter condition, setting `transformed *= 0.0` collapses the icosahedron to a 0-area point at its origin. GPU hardware primitive assembly automatically discards degenerate triangles during triangle setup, dropping fragment overhead to 0.
   - **Conclusion**: Retain `uScoreRange` (`vec2`), `uPriceRange` (`vec2`), `uFilterCluster` (`float`), and `uFilterRegion` (`float`) as the canonical GLSL uniforms, with the React props interface accepting intuitive ranges `scoreRange: [min, max]`, `priceRange: [min, max]`, `selectedClusterId: number | null`, `selectedRegionId: number | null`.

2. **Component Architecture for shadcn/ui Dashboard Controls (Feature 17)**:
   - Since `@radix-ui/*` is not in `package.json`, but `clsx`, `tailwind-merge`, and `lucide-react` are installed, the dashboard controls must be authored as clean, accessible, dark-velvet styled components using Tailwind CSS and `cn`.
   - The components required are:
     1. `frontend/src/lib/utils.ts`: standard `cn(...inputs)` helper using `clsx` and `twMerge`.
     2. `frontend/src/components/overlay/ControlHUD.tsx`: top-level floating HUD container hosting header stats, filter controls card, view toggles, and minimize button.
     3. `frontend/src/components/overlay/FilterSliders.tsx`: dual-thumb score range slider (80–100, step 1) and logarithmic/segmented price range slider ($4–$3,300, with quick preset buttons: All, Value <$25, Mid $25–$60, Cellar $60–$150, Collector >$150).
     4. `frontend/src/components/overlay/RegionSelector.tsx`: searchable dropdown filtering across 1,614 regions, with top-country pills (US, France, Italy, Spain, etc.) and search input.
     5. `frontend/src/components/overlay/WineDetailsDrawer.tsx`: slide-over inspection drawer for the selected wine.

3. **Sensory Twin & Budget Dupe Logic (Feature 19)**:
   - For a selected wine $W$ with score $S_W$ and price $P_W$:
   - Look up the 5 nearest neighbor indices:
     ```typescript
     const twinIndices = Array.from(dataset.neighbors.slice(W.id * 5, W.id * 5 + 5));
     const twins = twinIndices.map((idx) => dataset.meta.wines[idx]);
     ```
   - For each twin $T$:
     - **Super Budget Dupe**: $S_T \ge S_W$ and $P_T < P_W$. Highlight with glowing emerald badge: `🎯 BUDGET DUPE: Save $(P_W - P_T) with +(S_T - S_W) pts`.
     - **Cheaper Twin**: $S_T < S_W$ and $P_T < P_W$. Highlight with green price chip: `-$X cheaper`.
     - **Higher-Rated Twin**: $S_T > S_W$ and $P_T \ge P_W$. Highlight with amber badge: `+Y pts upgrade`.
   - Bidirectional interactivity:
     - Clicking any twin in the table invokes `setSelectedWineId(T.id)`, dynamically repopulating the drawer and focusing the camera.
     - Hovering any twin row invokes `setHoveredWineId(T.id)`, immediately scaling that instance by 2.8x in WebGL, illuminating its luminous fragment highlight, and rendering the 3D Bezier spline to it via Feature 16.

4. **State Management Solution**:
   - Two patterns are viable: React Context (`WineUIContext`) or Lifted State in `App.tsx`.
   - React Context (`WineUIContext` with custom hook `useWineUI`) is the cleanest architectural pattern because:
     - Eliminates prop drilling through `WineScene` down to `InstancedWines` and across overlay components.
     - Separates 3D rendering state from 2D DOM overlay state.
     - Does not require third-party state libraries (e.g. Zustand) that would alter `package.json`.
     - Provides fine-grained memoized dispatchers for slider scrubbing (`onScoreChange`, `onPriceChange`) preventing unnecessary full-tree re-renders.

---

## 3. Caveats

1. **Price Distribution Non-Linearity**:
   - In `winemag-data-130k-v2.csv`, 90% of wines are $\le \$85$, while the maximum price is $\$3,300$. A purely linear slider makes fine adjustments in the $\$15–\$50$ range virtually impossible.
   - Recommendation: Use a logarithmic or cubic power transform for the slider track, or provide instant preset chips (`<$25`, `$25–$60`, `$60–$150`, `$150+`) alongside numeric inputs.
2. **Region Dropdown DOM Virtualization / Search Cap**:
   - There are 1,614 geographic regions in `wine_meta.json`. Rendering all 1,614 option elements in a standard DOM `<select>` or open dropdown causes layout thrashing.
   - Recommendation: Filter the list using a search input and render only the top 50 matches or group by country pills.
3. **Shader Uniform Names Stability**:
   - `test_m3_webgl_buffers_and_shaders.py` strictly verifies `uScoreRange` and `uPriceRange`. Do NOT delete or rename these uniforms in `InstancedWines.tsx`. Keep `uScoreRange` (vec2) and `uPriceRange` (vec2).

---

## 4. Conclusion & Concrete Architectural Specifications

### Specification 1: `frontend/src/lib/utils.ts`

```typescript
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
```

---

### Specification 2: `frontend/src/components/overlay/FilterSliders.tsx`

**Responsibilities**:
- Dual-thumb score range slider covering 80 to 100 points (step 1).
- Non-linear price range slider covering $4 to $3,300 USD with quick preset chips.
- Dispatches changes to `filterState.scoreRange` and `filterState.priceRange`.

**TypeScript Interface**:
```typescript
export interface FilterSlidersProps {
  scoreRange: [number, number];
  priceRange: [number, number];
  minScore?: number; // default: 80
  maxScore?: number; // default: 100
  minPrice?: number; // default: 4
  maxPrice?: number; // default: 3300
  onScoreChange: (range: [number, number]) => void;
  onPriceChange: (range: [number, number]) => void;
  className?: string;
}
```

**Non-Linear Price Scale Transformation**:
```typescript
// Power scale (exponent 2.5) concentrates slider resolution on everyday $10 - $80 wines
export function sliderToPrice(norm: number, min: number = 4, max: number = 3300): number {
  const t = Math.max(0, Math.min(1, norm));
  return Math.round(min + Math.pow(t, 2.8) * (max - min));
}

export function priceToSlider(price: number, min: number = 4, max: number = 3300): number {
  const clamped = Math.max(min, Math.min(max, price));
  return Math.pow((clamped - min) / (max - min), 1.0 / 2.8);
}
```

**Price Presets**:
- "All" $\to [4, 3300]$
- "Value (<$25)" $\to [4, 25]$
- "Boutique ($25–$60)" $\to [25, 60]$
- "Cellar ($60–$150)" $\to [60, 150]$
- "Icon ($150+)" $\to [150, 3300]$

---

### Specification 3: `frontend/src/components/overlay/RegionSelector.tsx`

**Responsibilities**:
- Searchable geographic filter over the 1,614 appellations in `dataset.meta.regions`.
- Country filter chips for high-frequency wine regions: "All", "US", "France", "Italy", "Spain", "Portugal", "Chile", "Argentina", "Australia".
- Text search input matching `region_1`, `province`, or `country`.
- Capped rendering (maximum 50 items) for 60 FPS UI performance.

**TypeScript Interface**:
```typescript
import type { RegionMeta } from '../../types/wine';

export interface RegionSelectorProps {
  regions: readonly RegionMeta[];
  selectedRegionId: number | null;
  onSelectRegion: (regionId: number | null) => void;
  className?: string;
}
```

**Display Formatting**:
```typescript
function formatRegionLabel(r: RegionMeta): string {
  if (r.region_1 && r.region_1 !== 'Unknown') {
    return `${r.region_1}, ${r.province} (${r.country})`;
  }
  return `${r.province}, ${r.country}`;
}
```

---

### Specification 4: `frontend/src/components/overlay/WineDetailsDrawer.tsx`

**Responsibilities**:
- Slide-over inspection drawer on the right edge of the screen (`w-full sm:w-[480px]`).
- Displays full wine title, winery, grape variety, review score, price, and geographic appellation.
- Renders the sommelier tasting note (`description`) and matched aroma lexicon pills (`aroma_tags`).
- Evaluates and displays the Top 5 Sensory Twins table.
- Highlights **Super Budget Dupes** ($points \ge current$ and $price < current$) with glowing emerald badges and computed dollar savings.
- Supports interactive twin clicking (`onSelectTwin`) and twin hovering (`onHoverTwin`).

**TypeScript Interface**:
```typescript
import type { WineDetail, ClusterMeta, RegionMeta } from '../../types/wine';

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
}
```

**Sensory Twin Comparison Computation**:
```typescript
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
```

---

### Specification 5: `frontend/src/components/overlay/ControlHUD.tsx`

**Responsibilities**:
- Floating executive command center for the 3D dashboard.
- Hosts:
  - Header badge: record count (129,971), cluster count (10), 60 FPS counter.
  - Collapsible controls panel toggle.
  - Cluster Selector: 10 macro cluster pills with colors matching `SOMMELIER_PALETTE`.
  - Nested `FilterSliders` (dual score and price).
  - Nested `RegionSelector` (searchable 1,614 regions).
  - View Toggles:
    - Color Mode: Cluster (Sommelier Palette) vs Score vs Price.
    - Emissive Bloom (92+ point wines glow).
    - Fresnel Boundary Spheres.
    - 3D Bezier Splines.
  - Reset All Filters button.

**TypeScript Interface**:
```typescript
import type { WineDataset, FilterState } from '../../types/wine';

export interface ControlHUDProps {
  dataset: WineDataset;
  filterState: FilterState;
  onFilterChange: (filters: Partial<FilterState>) => void;
  onResetFilters: () => void;
  colorMode: 'cluster' | 'score' | 'price';
  onColorModeChange: (mode: 'cluster' | 'score' | 'price') => void;
  enableBloom: boolean;
  onToggleBloom: (enabled: boolean) => void;
  enableSpheres: boolean;
  onToggleSpheres: (enabled: boolean) => void;
  enableSplines: boolean;
  onToggleSplines: (enabled: boolean) => void;
  matchingCount?: number;
}
```

---

### Specification 6: State Management Architecture (`useWineUIState`)

Create `frontend/src/hooks/useWineUIState.ts` or wire directly in `App.tsx`:

```typescript
export interface WineUIState {
  filterState: FilterState;
  colorMode: 'cluster' | 'score' | 'price';
  enableBloom: boolean;
  enableSpheres: boolean;
  enableSplines: boolean;
  hoveredWineId: number | null;
  selectedWineId: number | null;
  isHUDMinimized: boolean;
}
```

**State Flow to R3F Scene**:
1. User adjusts slider or selects region in `ControlHUD`.
2. `filterState` updates cleanly.
3. `WineScene` forwards `filterState` to `InstancedWines`.
4. In `InstancedWines.tsx`:
   `uniformsRef.current.uScoreRange.value.set(filterState.scoreRange[0], filterState.scoreRange[1]);`
   `uniformsRef.current.uPriceRange.value.set(filterState.priceRange[0], filterState.priceRange[1]);`
   `uniformsRef.current.uFilterCluster.value = filterState.selectedClusterId ?? -1.0;`
   `uniformsRef.current.uFilterRegion.value = filterState.selectedRegionId ?? -1.0;`
5. On the GPU, excluded nodes scale to `0.0` and hardware triangle setup discards them in 0ms.
6. When user clicks any instance, `selectedWineId` is set, automatically opening `WineDetailsDrawer` and resolving its top-5 nearest neighbors from `dataset.neighbors`.

---

## 5. Verification Method

To independently verify this architectural investigation and subsequent implementation:

1. **Verify Existing TypeScript Build**:
   ```powershell
   cd c:\wine_review_dataviz\frontend
   npm run build
   ```
   Expected: Exits with code 0 (`tsc -b && vite build`), 0 errors.

2. **Verify Python Pipeline & Shader Contract Test Suite**:
   ```powershell
   cd c:\wine_review_dataviz
   python -m pytest
   ```
   Expected: 147 passed in <10s across all 11 test modules.

3. **Verify Metadata Cross-Validation**:
   ```powershell
   cd c:\wine_review_dataviz\frontend
   npx tsx scripts/test_metadata_crossval.ts
   ```
   Expected: 129,971 records match 100% between `wine_meta.json` and `wine_data.bin`.

4. **Verify Budget Dupe Test Method**:
   ```powershell
   cd c:\wine_review_dataviz
   python -m pytest tests/test_neighbors.py -k test_cheaper_sensory_twin_lookup
   ```
   Expected: 1 passed.

5. **Invalidation Conditions**:
   - Renaming `uScoreRange` or `uPriceRange` in `InstancedWines.tsx` breaks `tests/test_m3_webgl_buffers_and_shaders.py`.
   - Modifying `dataset.neighbors` indexing from uint32 causes integer wrapping when $N > 65,535$.
   - Dropping the `isInstanceVisible` CPU check allows raycasting to hit invisible (scaled to 0.0) instances.
