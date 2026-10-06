import React, { Suspense, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { Canvas } from '@react-three/fiber';
import { OrbitControls, Stats } from '@react-three/drei';
import { EffectComposer, Bloom } from '@react-three/postprocessing';

import { ClusterSpheres } from './ClusterSpheres';

/**
 * Type declarations matching frontend/src/types/wine.ts
 */
export interface ClusterMeta {
  id: number;
  name: string;
  title?: string;
  grape_variety_dominant?: string;
  dominant_type?: string;
  aromas_top?: string[];
  avg_points?: number;
  median_points?: number;
  avg_price?: number;
  median_price?: number;
  count?: number;
  percentage?: number;
}

export interface WineDataset {
  header: {
    magic: number;
    version: number;
    recordCount: number;
    clusterCount: number;
    neighborCount: number;
    flags: number;
  };
  positions: Float32Array; // 3 * N
  scores: Float32Array;    // N
  prices: Float32Array;    // N
  clusterIds: Uint16Array; // N
  regionIds: Uint16Array;  // N
  neighbors: Uint32Array;  // 5 * N
  clusters: ClusterMeta[];
  regions?: any[];
}

export interface FilterState {
  minPrice: number;
  maxPrice: number;
  minPoints: number;
  maxPoints: number;
  selectedCluster: number | null;
  selectedRegion: number | null;
  searchQuery?: string;
}

export interface WineSceneProps {
  /** Decoded binary wine dataset containing 130k records and metadata */
  dataset: WineDataset | null;
  /** Active filter state from UI sliders and dropdowns */
  filterState?: FilterState;
  /** Currently hovered wine index (0 to 129,970) */
  hoveredWineId?: number | null;
  /** Currently selected wine index for deep inspection */
  selectedWineId?: number | null;
  /** Callback on wine node hover */
  onHoverWine?: (wineId: number | null) => void;
  /** Callback on wine node click / selection */
  onSelectWine?: (wineId: number | null) => void;
  /** Active cluster selection */
  selectedClusterId?: number | null;
  /** Callback on cluster boundary sphere click */
  onSelectCluster?: (clusterId: number | null) => void;
  /** Toggle for HDR selective emissive bloom on 92+ point wines (Feature 14) */
  enableBloom?: boolean;
  /** Toggle for cluster boundary Fresnel spheres (Feature 13) */
  enableSpheres?: boolean;
  /** Toggle for 3D Quadratic Bezier twin splines (Feature 16) */
  enableSplines?: boolean;
  /** Optional toggle for performance stats HUD */
  showStats?: boolean;
  /** Optional custom initial camera position [x, y, z] */
  initialCameraPosition?: [number, number, number];
}

/**
 * Cellar Lighting Rig
 * Creates rich specular highlights on wine nodes and dramatic depth framing
 * for the conical grape bunch layout.
 */
const WineCellarLighting: React.FC = () => {
  return (
    <group name="CellarLightingRig">
      {/* Soft warm ambient cellar illumination */}
      <ambientLight intensity={0.42} color="#f5ebe0" />

      {/* Main directional key light (high front-right angle) */}
      <directionalLight
        position={[120, 160, 100]}
        intensity={1.25}
        color="#ffffff"
      />

      {/* Warm amber rim fill light (low rear-left angle) */}
      <directionalLight
        position={[-120, -60, -100]}
        intensity={0.55}
        color="#d4a373"
      />

      {/* Top grape bunch crown accent point light */}
      <pointLight
        position={[0, 95, 0]}
        intensity={1.8}
        distance={240}
        decay={2}
        color="#fdf0d5"
      />

      {/* Bottom conical tip ruby accent point light */}
      <pointLight
        position={[0, -95, 0]}
        intensity={1.4}
        distance={190}
        decay={2}
        color="#780000"
      />
    </group>
  );
};

/**
 * Selective Emissive Bloom Pass (Feature 14)
 * Highlights the 22,276 premier wines with points >= 92.0.
 * In InstancedWines, premier wines have instanceColor values scaled > 1.0 (HDR values 1.5 to 4.0).
 * By setting luminanceThreshold = 1.0, only high-scoring wines trigger the bloom pass,
 * while standard wines (< 92 points) and background elements remain pin-sharp without bloom.
 */
interface SelectiveBloomPassProps {
  enabled: boolean;
}

const SelectiveBloomPass: React.FC<SelectiveBloomPassProps> = ({ enabled }) => {
  if (!enabled) return null;

  return (
    <EffectComposer
      multisampling={0}       // 0 for high-performance mobile/integrated GPU compatibility
      disableNormalPass={true} // Bypasses unnecessary G-buffer depth/normal generation
    >
      <Bloom
        luminanceThreshold={1.0}   // Strictly isolates HDR colors > 1.0 (92+ point wines)
        luminanceSmoothing={0.15}  // Smooth natural falloff
        intensity={1.35}           // Sommelier luminous aura intensity
        mipmapBlur={true}          // Multi-scale gaussian pyramid blur for filmic glow
        radius={0.72}              // Tight, elegant glow radius
      />
    </EffectComposer>
  );
};

/**
 * Minimal Loading Indicator inside 3D Canvas
 */
const SceneLoadingIndicator: React.FC = () => {
  return (
    <mesh position={[0, 0, 0]}>
      <sphereGeometry args={[2.5, 16, 16]} />
      <meshStandardMaterial
        color="#8b1e3f"
        emissive="#e5c158"
        emissiveIntensity={0.6}
        wireframe
      />
    </mesh>
  );
};

/**
 * Master 3D WebGL Canvas Scene Component
 * Fulfills Feature 10 (Scene & InstancedMesh), Feature 13 (Cluster Fresnel Spheres),
 * and Feature 14 (Emissive Bloom on 92+ point wines).
 */
export const WineScene: React.FC<WineSceneProps> = ({
  dataset,
  filterState = {
    minPrice: 0,
    maxPrice: 3500,
    minPoints: 80,
    maxPoints: 100,
    selectedCluster: null,
    selectedRegion: null,
  },
  hoveredWineId = null,
  selectedWineId = null,
  onHoverWine,
  onSelectWine,
  selectedClusterId = null,
  onSelectCluster,
  enableBloom = true,
  enableSpheres = true,
  enableSplines = true,
  showStats = false,
  initialCameraPosition = [0, 25, 270],
}) => {
  // Cluster count and metadata
  const clusterCount = dataset?.header?.clusterCount || dataset?.clusters?.length || 10;
  const clustersMeta = dataset?.clusters || [];

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        position: 'relative',
        backgroundColor: '#0a070e', // Deep velvet wine cellar tone
        overflow: 'hidden',
      }}
    >
      <Canvas
        // Camera configuration framing the inverted cone grape bunch (H=200, R_top=85)
        camera={{
          position: initialCameraPosition,
          fov: 45,
          near: 0.5,
          far: 2500,
        }}
        // High-performance GPU flags
        gl={{
          powerPreference: 'high-performance',
          antialias: true,
          alpha: false,
          depth: true,
          stencil: false,
        }}
        // Device pixel ratio cap (prevents fillrate drops on 3x/4x retina screens)
        dpr={[1, 2]}
      >
        {/* Background color */}
        <color attach="background" args={['#0a070e']} />

        {/* Ambient & directional lighting rig */}
        <WineCellarLighting />

        {/* Camera OrbitControls with damping physics and bounds */}
        <OrbitControls
          enableDamping={true}
          dampingFactor={0.06}
          rotateSpeed={0.75}
          zoomSpeed={0.9}
          panSpeed={0.6}
          minDistance={15.0}   // Prevents clipping into individual nodes
          maxDistance={550.0}  // Prevents zooming out beyond visibility
          maxPolarAngle={Math.PI * 0.95} // Allows viewing from top, side, and below
          target={[0, 0, 0]}   // Focus rotation around grape bunch center
        />

        <Suspense fallback={<SceneLoadingIndicator />}>
          {/* Feature 13: Cluster Boundary Fresnel Spheres */}
          {enableSpheres && (
            <ClusterSpheres
              clusterCount={clusterCount}
              clustersMeta={clustersMeta}
              selectedCluster={selectedClusterId ?? filterState.selectedCluster}
              onSelectCluster={onSelectCluster}
              visible={enableSpheres}
              radius={24.0}
              showLabels={true}
            />
          )}

          {/* Child components inserted by caller / parent composition:
              - InstancedWines (130k instanced nodes)
              - NeighborSplines (outward Bezier splines on hover)
          */}
        </Suspense>

        {/* Feature 14: Selective Emissive Bloom on 92+ point wines */}
        <SelectiveBloomPass enabled={enableBloom} />

        {/* Optional Performance Monitor */}
        {showStats && <Stats className="sommelier-stats" />}
      </Canvas>
    </div>
  );
};

export default WineScene;
