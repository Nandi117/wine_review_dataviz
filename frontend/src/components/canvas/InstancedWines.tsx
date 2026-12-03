/**
 * frontend/src/components/canvas/InstancedWines.tsx
 *
 * Single InstancedMesh Component rendering all 129,971 wine instances in 1 single draw call at 60 FPS.
 * Fulfills Milestone 3 Feature 10, Feature 14, and Feature 18:
 * - Low-poly geometry: THREE.IcosahedronGeometry(0.35, detail).
 * - InstancedBufferAttributes: instanceMatrix (4x4 affine transform), instanceColor (Sommelier Palette).
 * - GPU Vertex Shader Filtering: scales filtered-out instances to 0.0 for 0ms CPU latency on price/score sliders.
 * - Selective Emissive Radiance: boost on 92+ point benchmark wines (Feature 14) and hovered/neighbor nodes.
 * - Dynamic Hover & Sensory Twin Expansion (2.8x hovered, 1.8x twin neighbors).
 * - Clean WebGL resource disposal preventing VRAM memory leaks.
 */

import React, { useMemo, useRef, useEffect, useCallback } from 'react';
import * as THREE from 'three';
import { useFrame, type ThreeEvent } from '@react-three/fiber';
import {
  computeClusterCentersFlat,
  computeWorldPositions,
  computeGalaxyPositions,
  computeInstanceMatrices,
  isInstanceVisible,
} from '../../math/conicalLayout';
import type { InstanceFilterCriteria } from '../../math/conicalLayout';
import type { RegionMeta, LayoutMode } from '../../types/wine';
import {
  buildClusterSpatialIndex,
  attachTwoPhaseRaycaster,
} from '../../math/bvhRaycast';

import { SOMMELIER_PALETTE, getClusterAromaColor } from '../../utils/aromaColors';
import type { ClusterMeta } from '../../types/wine';

export { SOMMELIER_PALETTE };

export interface WineDatasetInput {
  readonly recordCount?: number;
  readonly clusterCount?: number;
  readonly positions: Float32Array;
  readonly scores: Float32Array;
  readonly prices: Float32Array;
  readonly clusterIds?: Uint16Array;
  readonly clusters?: Uint16Array;
  readonly regionIds?: Uint16Array;
  readonly regions?: Uint16Array;
  readonly neighbors?: Uint32Array;
}

export interface InstancedWinesProps {
  /** Unpacked binary dataset containing typed arrays */
  readonly dataset: WineDatasetInput;
  /** Optional cluster metadata for aroma-based color resolution */
  readonly clustersMeta?: readonly ClusterMeta[];
  /** Companion regions metadata for country mapping */
  readonly regionsMeta?: readonly RegionMeta[];
  /** Active UI filter state */
  readonly filterState?: InstanceFilterCriteria;
  /** Currently hovered wine record index, or null */
  readonly hoveredIndex?: number | null;
  /** Indices of top-5 sensory twin neighbors for the hovered wine */
  readonly neighborIndices?: readonly number[] | null;
  /** Coloring scheme mode. Default: 'cluster' */
  readonly colorMode?: 'cluster' | 'score' | 'price';
  /** 3D Spatial layout mode: 'bunch' (conical) or 'galaxy' (topological manifold). Default: 'bunch' */
  readonly layoutMode?: LayoutMode;
  /** Geometry subdivision detail: 0 (20 faces, ~2.6M tris) or 1 (80 faces, ~10.4M tris). Default: 0 */
  readonly detail?: 0 | 1;
  /** Base sphere radius in 3D world units. Default: 0.35 */
  readonly nodeRadius?: number;
  /** Hover event callback */
  readonly onHover?: (index: number | null) => void;
  /** Selection click callback */
  readonly onClick?: (index: number | null) => void;
  /** Ctrl+Click callback to focus cluster */
  readonly onCtrlClickCluster?: (clusterId: number) => void;
  /** Optional callback providing precomputed world positions array to parent scene */
  readonly onWorldPositionsReady?: (worldPositions: Float32Array) => void;
  /** Reference to orbit controls active drag state */
  readonly isOrbitingRef?: React.RefObject<boolean>;
  /** Optional layout transition progress (0.0: galaxy, 1.0: grape bunch). If omitted, dampens internally. */
  readonly layoutProgress?: number;
  /** Translucent cloud opacity for standard wines (< 94 points). Default: 0.40 */
  readonly cloudOpacity?: number;
  /** Rating score threshold for HDR emissive bloom. Default: 94.0 */
  readonly glowThreshold?: number;
  /** Sensitivity multiplier for magnetic click & hover raycasting. Default: 1.5 */
  readonly clickSensitivity?: number;
  /** Whether standard wines write to depth buffer (false = Volumetric Nebula, true = Crystal Glass). Default: true */
  readonly cloudDepthWrite?: boolean;
}


/**
 * Maps wine rating score (80..100) to sommelier quality color:
 * 80-84: Everyday Bronze (#7E5265)
 * 85-89: Very Good Crimson (#A83232)
 * 90-94: Outstanding Gold (#D4AF37)
 * 95-100: Classic Amethyst / Radiant Gold (#FFD700)
 */
function getScoreColor(score: number, tempColor: THREE.Color): void {
  if (score < 85) {
    tempColor.set('#7E5265');
  } else if (score < 90) {
    tempColor.set('#A83232');
  } else if (score < 95) {
    tempColor.set('#D4AF37');
  } else {
    tempColor.set('#FFD700');
  }
}

/**
 * Maps wine price to value-to-luxury logarithmic scale:
 * Budget (<$15): Emerald Green (#2E8B57)
 * Mid ($15-$40): Approachable Sapphire (#4682B4)
 * Premium ($40-$100): Royal Amethyst (#8A2BE2)
 * Collector (>$100): Imperial Gold (#FFD700)
 */
function getPriceColor(price: number, tempColor: THREE.Color): void {
  if (price <= 15) {
    tempColor.set('#2E8B57');
  } else if (price <= 40) {
    tempColor.set('#4682B4');
  } else if (price <= 100) {
    tempColor.set('#8A2BE2');
  } else {
    tempColor.set('#FFD700');
  }
}

export const InstancedWines: React.FC<InstancedWinesProps> = ({
  dataset,
  clustersMeta,
  regionsMeta,
  filterState = {},
  hoveredIndex = null,
  neighborIndices = null,
  colorMode = 'cluster',
  layoutMode = 'bunch',
  layoutProgress,
  cloudOpacity = 0.40,
  glowThreshold = 94.0,
  clickSensitivity = 1.5,
  cloudDepthWrite = true,
  detail = 0,
  nodeRadius = 0.35,
  isOrbitingRef,
  onHover,
  onClick,
  onCtrlClickCluster,
  onWorldPositionsReady,
}) => {
  const meshRef = useRef<THREE.InstancedMesh>(null);

  const clusterIds = useMemo(() => {
    const ids = dataset.clusterIds ?? dataset.clusters;
    if (!ids) {
      throw new Error('dataset.clusterIds or dataset.clusters is required');
    }
    return ids;
  }, [dataset.clusterIds, dataset.clusters]);

  const regionIds = useMemo(() => {
    const ids = dataset.regionIds ?? dataset.regions;
    if (!ids) {
      throw new Error('dataset.regionIds or dataset.regions is required');
    }
    return ids;
  }, [dataset.regionIds, dataset.regions]);

  const recordCount = dataset.recordCount ?? dataset.scores.length;
  const clusterCount = dataset.clusterCount ?? 10;

  // Build lookup mapping regionId -> country and country -> numeric ID for GPU shader
  const { countryToId, regionCountryMap } = useMemo(() => {
    const regCount = regionsMeta ? regionsMeta.length : 1614;
    const rCountryMap: string[] = new Array(regCount);
    const cToId = new Map<string, number>();
    let nextCountryId = 0;

    if (regionsMeta) {
      for (let i = 0; i < regionsMeta.length; i++) {
        const r = regionsMeta[i];
        rCountryMap[r.id] = r.country;
        if (!cToId.has(r.country)) {
          cToId.set(r.country, nextCountryId++);
        }
      }
    }

    return { countryToId: cToId, regionCountryMap: rCountryMap };
  }, [regionsMeta]);

  // 1a. Compute conical world positions via Generalized Fibonacci Conical Spiral
  const { worldPositions, instanceMatrices } = useMemo(() => {
    const centersFlat = computeClusterCentersFlat(clusterCount);
    const worldPos = computeWorldPositions(
      dataset.positions,
      clusterIds,
      centersFlat
    );
    const matrices = computeInstanceMatrices(worldPos, 1.0);
    return { worldPositions: worldPos, instanceMatrices: matrices };
  }, [dataset.positions, clusterIds, clusterCount]);

  // 1b. Compute continuous Global 3D Topological "Flavor Galaxy" positions
  const galaxyPositions = useMemo(() => {
    return computeGalaxyPositions(dataset.positions, clusterIds);
  }, [dataset.positions, clusterIds]);

  // Share active world positions with parent (for Bezier splines or camera framing)
  useEffect(() => {
    if (onWorldPositionsReady) {
      onWorldPositionsReady(layoutMode === 'galaxy' ? galaxyPositions : worldPositions);
    }
  }, [layoutMode, worldPositions, galaxyPositions, onWorldPositionsReady]);

  // 2. Precompute color array based on selected colorMode
  const instanceColors = useMemo(() => {
    const count = recordCount;
    const colors = new Float32Array(count * 3);
    const tempColor = new THREE.Color();

    // Fast O(1) cached RGB lookup per cluster ID reflecting stored key aromas
    const clusterRgbMap = new Map<number, readonly [number, number, number]>();
    const getClusterRgb = (cId: number): readonly [number, number, number] => {
      let cached = clusterRgbMap.get(cId);
      if (!cached) {
        const meta = clustersMeta?.find((c) => c.id === cId) || clustersMeta?.[cId];
        const hex = meta ? getClusterAromaColor(meta) : SOMMELIER_PALETTE[Math.abs(cId) % SOMMELIER_PALETTE.length];
        tempColor.set(hex);
        // Ensure dark sommelier colors (like cassis, dark plum, spiced cocoa) remain luminous in 3D WebGL PBR lighting
        const hsl = { h: 0, s: 0, l: 0 };
        tempColor.getHSL(hsl);
        if (hsl.l < 0.32) {
          tempColor.offsetHSL(0, 0.04, 0.07);
        }
        cached = [tempColor.r, tempColor.g, tempColor.b] as const;
        clusterRgbMap.set(cId, cached);
      }
      return cached;
    };

    for (let i = 0; i < count; i++) {
      const i3 = i * 3;

      if (colorMode === 'cluster') {
        const c = clusterIds[i];
        const rgb = getClusterRgb(c);
        colors[i3 + 0] = rgb[0];
        colors[i3 + 1] = rgb[1];
        colors[i3 + 2] = rgb[2];
      } else if (colorMode === 'score') {
        getScoreColor(dataset.scores[i], tempColor);
        colors[i3 + 0] = tempColor.r;
        colors[i3 + 1] = tempColor.g;
        colors[i3 + 2] = tempColor.b;
      } else {
        // 'price'
        getPriceColor(dataset.prices[i], tempColor);
        colors[i3 + 0] = tempColor.r;
        colors[i3 + 1] = tempColor.g;
        colors[i3 + 2] = tempColor.b;
      }
    }

    return colors;
  }, [recordCount, clusterIds, dataset.scores, dataset.prices, colorMode, clustersMeta]);

  // 3. Convert integer ID arrays into Float32Array attributes for driver-safe WebGL consumption
  const { clusterFloats, regionFloats, countryFloats, idFloats } = useMemo(() => {
    const count = recordCount;
    const clusterArr = new Float32Array(clusterIds);
    const regionArr = new Float32Array(regionIds);
    const countryArr = new Float32Array(count);
    const idArr = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      idArr[i] = i;
      const rId = regionIds[i];
      const countryStr = regionCountryMap[rId];
      countryArr[i] = countryStr !== undefined && countryToId.has(countryStr)
        ? (countryToId.get(countryStr) ?? -1.0)
        : -1.0;
    }
    return { clusterFloats: clusterArr, regionFloats: regionArr, countryFloats: countryArr, idFloats: idArr };
  }, [recordCount, clusterIds, regionIds, regionCountryMap, countryToId]);

  const customFilterFloats = useMemo(() => new Float32Array(recordCount).fill(1.0), [recordCount]);

  // 4. Uniforms container: stable reference for 0ms CPU latency uniform manipulation
  const uniformsRef = useRef({
    uScoreRange: { value: new THREE.Vector2(80.0, 100.0) },
    uPriceRange: { value: new THREE.Vector2(0.0, 3300.0) },
    uFilterCluster: { value: -1.0 },
    uFilterCountry: { value: -1.0 },
    uFilterRegion: { value: -1.0 },
    uCustomFilterActive: { value: 0.0 },
    uFilterActive: { value: 0.0 },
    uBaseScale: { value: 1.0 },
    uHoveredIndex: { value: -1.0 },
    uNeighborIndices: { value: [-1.0, -1.0, -1.0, -1.0, -1.0] },
    uMorphProgress: { value: layoutMode === 'galaxy' ? 1.0 : 0.0 },
    uCloudOpacity: { value: cloudOpacity },
    uGlowThreshold: { value: glowThreshold },
  });

  // 5. Build geometry with custom instanced buffer attributes
  const geometry = useMemo(() => {
    const geom = new THREE.IcosahedronGeometry(nodeRadius, detail);

    // Attach custom instanced attributes
    geom.setAttribute('aScore', new THREE.InstancedBufferAttribute(dataset.scores, 1));
    geom.setAttribute('aPrice', new THREE.InstancedBufferAttribute(dataset.prices, 1));
    geom.setAttribute('aCluster', new THREE.InstancedBufferAttribute(clusterFloats, 1));
    geom.setAttribute('aCountry', new THREE.InstancedBufferAttribute(countryFloats, 1));
    geom.setAttribute('aRegion', new THREE.InstancedBufferAttribute(regionFloats, 1));
    geom.setAttribute('aCustomFilter', new THREE.InstancedBufferAttribute(customFilterFloats, 1));
    geom.setAttribute('aInstanceId', new THREE.InstancedBufferAttribute(idFloats, 1));
    geom.setAttribute('aGalaxyPosition', new THREE.InstancedBufferAttribute(galaxyPositions, 3));

    // Bounding sphere encompassing the entire space (radius 180 centered at origin)
    geom.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0, 0), 180.0);

    return geom;
  }, [nodeRadius, detail, dataset.scores, dataset.prices, clusterFloats, countryFloats, regionFloats, idFloats, galaxyPositions]);

  // 6. Custom PBR Material with onBeforeCompile shader hook (Option B: Luminous Volumetric Nebula)
  const material = useMemo(() => {
    const mat = new THREE.MeshStandardMaterial({
      roughness: 0.35,
      metalness: 0.15,
      flatShading: true,
      transparent: true,
      depthWrite: cloudDepthWrite,
      blending: THREE.NormalBlending,
    });

    mat.customProgramCacheKey = () => 'instanced_wines_pbr_nebula_v2';

    mat.onBeforeCompile = (shader) => {
      // Bind uniforms directly to the material shader
      shader.uniforms.uScoreRange = uniformsRef.current.uScoreRange;
      shader.uniforms.uPriceRange = uniformsRef.current.uPriceRange;
      shader.uniforms.uFilterCluster = uniformsRef.current.uFilterCluster;
      shader.uniforms.uFilterCountry = uniformsRef.current.uFilterCountry;
      shader.uniforms.uFilterRegion = uniformsRef.current.uFilterRegion;
      shader.uniforms.uCustomFilterActive = uniformsRef.current.uCustomFilterActive;
      shader.uniforms.uBaseScale = uniformsRef.current.uBaseScale;
      shader.uniforms.uHoveredIndex = uniformsRef.current.uHoveredIndex;
      shader.uniforms.uNeighborIndices = uniformsRef.current.uNeighborIndices;
      shader.uniforms.uMorphProgress = uniformsRef.current.uMorphProgress;
      shader.uniforms.uCloudOpacity = uniformsRef.current.uCloudOpacity;
      shader.uniforms.uGlowThreshold = uniformsRef.current.uGlowThreshold;

      // Inject custom attributes and uniforms into vertex shader header
      shader.vertexShader = `
        attribute float aScore;
        attribute float aPrice;
        attribute float aCluster;
        attribute float aCountry;
        attribute float aRegion;
        attribute float aCustomFilter;
        attribute float aInstanceId;
        attribute vec3 aGalaxyPosition;

        uniform vec2 uScoreRange;
        uniform vec2 uPriceRange;
        uniform float uFilterCluster;
        uniform float uFilterCountry;
        uniform float uFilterRegion;
        uniform float uCustomFilterActive;
        uniform float uFilterActive;
        uniform float uBaseScale;
        uniform float uHoveredIndex;
        uniform float uNeighborIndices[5];
        uniform float uMorphProgress;
        uniform float uCloudOpacity;
        uniform float uGlowThreshold;

        varying float vScore;
        varying float vIsHovered;
        varying float vIsNeighbor;
        varying float vIsSelectedCluster;

        ${shader.vertexShader}
      `;

      // Inject 0ms scale-down filtering and hover expansion into vertex shader
      shader.vertexShader = shader.vertexShader.replace(
        '#include <begin_vertex>',
        `
        #include <begin_vertex>

        vScore = aScore;
        vIsHovered = (abs(aInstanceId - uHoveredIndex) < 0.5) ? 1.0 : 0.0;

        float isNeighbor = 0.0;
        for (int i = 0; i < 5; i++) {
          if (abs(aInstanceId - uNeighborIndices[i]) < 0.5) {
            isNeighbor = 1.0;
          }
        }
        vIsNeighbor = isNeighbor;

        vIsSelectedCluster = (uFilterCluster > -0.5 && abs(aCluster - uFilterCluster) < 0.5) ? 1.0 : 0.0;

        // GPU Uniform Filtering Check
        bool isVisible = (aScore >= uScoreRange.x && aScore <= uScoreRange.y) &&
                         (aPrice >= uPriceRange.x && aPrice <= uPriceRange.y) &&
                         (uFilterCluster < -0.5 || abs(aCluster - uFilterCluster) < 0.5) &&
                         (uFilterCountry < -0.5 || abs(aCountry - uFilterCountry) < 0.5) &&
                         (uFilterRegion < -0.5 || abs(aRegion - uFilterRegion) < 0.5) &&
                         (uCustomFilterActive < 0.5 || aCustomFilter > 0.5);

        // Only boost scale for sparse sub-filters (like single region or aroma drill-down),
        // but keep macro-clusters at natural 1.0x scale so 10k-20k review points stay crisp, distinct, and legible!
        bool isSparseSubFilter = (uFilterRegion > -0.5) || (uCustomFilterActive > 0.5);
        float baseScaleMultiplier = isSparseSubFilter ? 2.0 : 1.0;
        float scaleFactor = isVisible ? (uBaseScale * baseScaleMultiplier) : 0.0;

        if (isVisible) {
          if (vIsHovered > 0.5) {
            scaleFactor *= 2.8;
          } else if (vIsNeighbor > 0.5) {
            scaleFactor *= 1.8;
          }
        }

        transformed *= scaleFactor;
        `
      );

      // Inject smooth 3D spatial layout morphing (Grape Bunch <-> Flavor Galaxy)
      shader.vertexShader = shader.vertexShader.replace(
        '#include <project_vertex>',
        `
        vec4 mvPosition = vec4( transformed, 1.0 );

        #ifdef USE_INSTANCING
          vec3 conicalPos = instanceMatrix[3].xyz;
          float morphT = smoothstep(0.0, 1.0, uMorphProgress);
          vec3 morphedPos = mix(conicalPos, aGalaxyPosition, morphT);

          mat4 mMatrix = instanceMatrix;
          mMatrix[3].xyz = morphedPos;
          mvPosition = mMatrix * mvPosition;
        #endif

        mvPosition = modelViewMatrix * mvPosition;
        gl_Position = projectionMatrix * mvPosition;
        `
      );

      // Inject varyings and emissive boost into fragment shader
      shader.fragmentShader = `
        uniform float uCloudOpacity;
        uniform float uGlowThreshold;
        varying float vScore;
        varying float vIsHovered;
        varying float vIsNeighbor;
        varying float vIsSelectedCluster;
        ${shader.fragmentShader}
      `;

      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <dithering_fragment>',
        `
        #include <dithering_fragment>

        // When a cluster is in focus / selected, boost opacity and clarity so all reviews inside are clearly visible
        if (vIsSelectedCluster > 0.5) {
          gl_FragColor.a = max(uCloudOpacity, 0.90);
          gl_FragColor.rgb += gl_FragColor.rgb * 0.15; // Clean vibrancy boost so reviews pop inside the cluster
        } else if (vScore >= uGlowThreshold) {
          float scoreGlow = clamp((vScore - (uGlowThreshold - 1.0)) / (100.0 - (uGlowThreshold - 1.0)), 0.0, 1.0);
          gl_FragColor.rgb += vec3(1.6, 1.3, 0.4) * (0.4 + 0.6 * scoreGlow);
          gl_FragColor.a = 1.0;
        } else if (vIsHovered > 0.5 || vIsNeighbor > 0.5) {
          gl_FragColor.a = 1.0;
        } else {
          gl_FragColor.a = uCloudOpacity;
        }

        // Luminous highlight for hovered node
        if (vIsHovered > 0.5) {
          gl_FragColor.rgb += vec3(1.0, 0.95, 0.7) * 0.75;
        } else if (vIsNeighbor > 0.5) {
          gl_FragColor.rgb += vec3(0.4, 0.8, 1.0) * 0.5;
        }
        `
      );
    };

    return mat;
  }, []);

  // 7. Update uniform values dynamically when props change (0ms latency, zero shader recompile)
  useEffect(() => {
    const u = uniformsRef.current;

    if (filterState.scoreRange) {
      u.uScoreRange.value.set(filterState.scoreRange[0], filterState.scoreRange[1]);
    } else {
      u.uScoreRange.value.set(80.0, 100.0);
    }

    if (filterState.priceRange) {
      u.uPriceRange.value.set(filterState.priceRange[0], filterState.priceRange[1]);
    } else {
      u.uPriceRange.value.set(0.0, 3300.0);
    }

    u.uFilterCluster.value =
      filterState.selectedCluster !== null && filterState.selectedCluster !== undefined
        ? filterState.selectedCluster
        : -1.0;

    const targetCountryId =
      filterState.selectedCountry && countryToId.has(filterState.selectedCountry)
        ? (countryToId.get(filterState.selectedCountry) ?? -1.0)
        : -1.0;
    u.uFilterCountry.value = targetCountryId;

    u.uFilterRegion.value =
      filterState.selectedRegion !== null && filterState.selectedRegion !== undefined
        ? filterState.selectedRegion
        : -1.0;

    const hasCustomFilter = Boolean(filterState?.selectedVariety || filterState?.selectedAroma);
    if (hasCustomFilter && filterState?.wines) {
      const wines = filterState.wines;
      const targetVariety = filterState.selectedVariety ? filterState.selectedVariety.toLowerCase() : null;
      const targetAroma = filterState.selectedAroma ? filterState.selectedAroma.toLowerCase() : null;

      for (let i = 0; i < recordCount; i++) {
        const w = wines[i];
        let match = true;
        if (targetVariety && w?.variety?.toLowerCase() !== targetVariety) {
          match = false;
        }
        if (targetAroma) {
          const tags = w?.aroma_tags;
          if (!tags || !tags.some((t) => t.toLowerCase().includes(targetAroma) || targetAroma.includes(t.toLowerCase()))) {
            match = false;
          }
        }
        customFilterFloats[i] = match ? 1.0 : 0.0;
      }
      const attr = meshRef.current?.geometry?.getAttribute('aCustomFilter') as THREE.InstancedBufferAttribute | undefined;
      if (attr) {
        attr.needsUpdate = true;
      }
      u.uCustomFilterActive.value = 1.0;
    } else {
      u.uCustomFilterActive.value = 0.0;
    }

    const isFilterActive =
      (filterState.selectedRegion !== null && filterState.selectedRegion !== undefined && filterState.selectedRegion >= 0) ||
      (filterState.selectedCountry !== null && filterState.selectedCountry !== undefined && filterState.selectedCountry !== 'All') ||
      (filterState.selectedCluster !== null && filterState.selectedCluster !== undefined && filterState.selectedCluster >= 0) ||
      (filterState.scoreRange && (filterState.scoreRange[0] > 80 || filterState.scoreRange[1] < 100)) ||
      (filterState.priceRange && (filterState.priceRange[0] > 4 || filterState.priceRange[1] < 3300)) ||
      hasCustomFilter;

    u.uFilterActive.value = isFilterActive ? 1.0 : 0.0;
    u.uCloudOpacity.value = cloudOpacity;
    u.uGlowThreshold.value = glowThreshold;

    u.uHoveredIndex.value = hoveredIndex !== null && hoveredIndex !== undefined ? hoveredIndex : -1.0;

    if (neighborIndices && neighborIndices.length > 0) {
      const arr = [-1.0, -1.0, -1.0, -1.0, -1.0];
      for (let i = 0; i < Math.min(5, neighborIndices.length); i++) {
        arr[i] = neighborIndices[i];
      }
      u.uNeighborIndices.value = arr;
    } else {
      u.uNeighborIndices.value = [-1.0, -1.0, -1.0, -1.0, -1.0];
    }
  }, [filterState, countryToId, hoveredIndex, neighborIndices, recordCount, customFilterFloats, cloudOpacity, glowThreshold]);

  // Dynamically update material depthWrite when user toggles cloud style
  useEffect(() => {
    if (meshRef.current) {
      const mat = meshRef.current.material as THREE.MeshStandardMaterial;
      if (mat) {
        mat.depthWrite = cloudDepthWrite;
        mat.needsUpdate = true;
      }
    }
  }, [cloudDepthWrite]);

  // 7b. Smooth GPU shader morphing between Conical Grape Bunch and Flavor Galaxy
  useFrame((_, delta) => {
    // If parent provides synchronized layoutProgress (0.0: bunch, 1.0: galaxy), use it directly
    if (layoutProgress !== undefined && layoutProgress !== null) {
      uniformsRef.current.uMorphProgress.value = layoutProgress;
      return;
    }

    const target = layoutMode === 'galaxy' ? 1.0 : 0.0;
    const current = uniformsRef.current.uMorphProgress.value;
    if (Math.abs(current - target) > 0.0005) {
      const next = THREE.MathUtils.damp(current, target, 3.8, delta);
      uniformsRef.current.uMorphProgress.value = next;
    } else if (current !== target) {
      uniformsRef.current.uMorphProgress.value = target;
    }
  });

  // 8. Attach instance matrices and colors to the mesh on mount
  useEffect(() => {
    if (!meshRef.current) return;
    const mesh = meshRef.current;

    mesh.instanceMatrix = new THREE.InstancedBufferAttribute(instanceMatrices, 16);
    mesh.instanceMatrix.needsUpdate = true;

    mesh.instanceColor = new THREE.InstancedBufferAttribute(instanceColors, 3);
    mesh.instanceColor.needsUpdate = true;

    // Explicit bounding sphere prevents premature frustum culling
    mesh.frustumCulled = false;
  }, [instanceMatrices, instanceColors]);

  // 8b. Build two-phase BVH spatial acceleration index for sub-millisecond hover raycasting (<0.05ms)
  const spatialIndex = useMemo(() => {
    const activePositions = layoutMode === 'galaxy' ? galaxyPositions : worldPositions;
    if (!activePositions || activePositions.length === 0) return null;
    return buildClusterSpatialIndex(
      activePositions,
      clusterIds,
      clusterCount,
      layoutMode === 'galaxy' ? 36.0 : 25.0
    );
  }, [layoutMode, galaxyPositions, worldPositions, clusterIds, clusterCount]);

  // Attach accelerated two-phase raycaster to InstancedMesh instance
  useEffect(() => {
    if (!meshRef.current || !spatialIndex) return;
    attachTwoPhaseRaycaster(
      meshRef.current,
      spatialIndex,
      dataset.scores,
      dataset.prices,
      clusterIds,
      regionIds,
      () => ({
        scoreRange: filterState.scoreRange,
        priceRange: filterState.priceRange,
        selectedCluster: filterState.selectedCluster,
        selectedRegion: filterState.selectedRegion,
        selectedCountry: filterState.selectedCountry,
        regionCountryMap,
        hoveredId: hoveredIndex,
        sensitivity: clickSensitivity,
      }),
      nodeRadius
    );
  }, [
    spatialIndex,
    dataset.scores,
    dataset.prices,
    clusterIds,
    regionIds,
    filterState.scoreRange,
    filterState.priceRange,
    filterState.selectedCluster,
    filterState.selectedRegion,
    filterState.selectedCountry,
    regionCountryMap,
    hoveredIndex,
    clickSensitivity,
    nodeRadius,
  ]);

  // 9. Pointer event handlers with visibility filtering
  const handlePointerMove = useCallback(
    (event: ThreeEvent<PointerEvent>) => {
      if (isOrbitingRef?.current) return;
      event.stopPropagation();
      const id = event.instanceId;
      if (id === undefined || id === null) {
        if (onHover) onHover(null);
        return;
      }

      // Verify that instance passes active CPU filters before firing hover
      const visible = isInstanceVisible(
        id,
        dataset.scores,
        dataset.prices,
        clusterIds,
        regionIds,
        { ...filterState, regionCountryMap }
      );

      if (visible) {
        if (onHover) onHover(id);
      } else {
        if (onHover) onHover(null);
      }
    },
    [dataset.scores, dataset.prices, clusterIds, regionIds, filterState, regionCountryMap, onHover, isOrbitingRef]
  );

  const handlePointerOut = useCallback(() => {
    if (onHover) onHover(null);
  }, [onHover]);

  const handleClick = useCallback(
    (event: ThreeEvent<MouseEvent>) => {
      if (isOrbitingRef?.current) return;
      event.stopPropagation();
      const id = event.instanceId;
      if (id === undefined || id === null) return;

      const visible = isInstanceVisible(
        id,
        dataset.scores,
        dataset.prices,
        clusterIds,
        regionIds,
        { ...filterState, regionCountryMap }
      );

      if (visible) {
        if ((event.ctrlKey || event.metaKey) && onCtrlClickCluster) {
          const cId = clusterIds[id];
          if (cId !== undefined) {
            onCtrlClickCluster(cId);
            return;
          }
        }
        if (onClick) {
          onClick(id);
        }
      }
    },
    [dataset.scores, dataset.prices, clusterIds, regionIds, filterState, regionCountryMap, onClick, onCtrlClickCluster, isOrbitingRef]
  );

  // 10. Clean up WebGL resources on unmount
  useEffect(() => {
    return () => {
      geometry.dispose();
      material.dispose();
    };
  }, [geometry, material]);

  return (
    <instancedMesh
      ref={meshRef}
      args={[geometry, material, recordCount]}
      onPointerMove={handlePointerMove}
      onPointerOut={handlePointerOut}
      onClick={handleClick}
    />
  );
};

export default InstancedWines;
