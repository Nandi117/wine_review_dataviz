import React, { Suspense, useRef, useState, useMemo, useEffect } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { OrbitControls, Stats } from '@react-three/drei';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import * as THREE from 'three';
import { EffectComposer, Bloom } from '@react-three/postprocessing';

import type { WineDataset, FilterState, LayoutMode } from '../../types/wine';
import { DEFAULT_FILTER_STATE } from '../../types/wine';
import { computeClusterCenters, computeGalaxyCentersFlat, isInstanceVisible } from '../../math/conicalLayout';
import { ClusterSpheres } from './ClusterSpheres';
import { InstancedWines } from './InstancedWines';
import { NeighborSplines } from './NeighborSplines';
import { GrapeStem } from './GrapeStem';

export interface WineSceneProps {
  /** Decoded binary wine dataset containing 130k records and metadata */
  dataset: WineDataset | null;
  /** Active filter state from UI sliders and dropdowns */
  filterState?: FilterState;
  /** 3D Spatial layout mode: 'bunch' (conical) or 'galaxy' (topological manifold) */
  layoutMode?: LayoutMode;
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
  /** Explicit camera focus request (only triggered when user clicks cluster in left controller HUD) */
  cameraFocusRequest?: { clusterId: number | null; timestamp: number } | null;
  /** Callback on cluster boundary sphere click */
  onSelectCluster?: (clusterId: number | null) => void;
  /** Callback on Ctrl+click on cluster sphere or wine to focus cluster & open breakdown */
  onCtrlClickCluster?: (clusterId: number) => void;
  /** Coloring scheme mode. Default: 'cluster' */
  colorMode?: 'cluster' | 'score' | 'price';
  /** Toggle for HDR selective emissive bloom on 92+ point wines (Feature 14) */
  enableBloom?: boolean;
  /** Toggle for cluster boundary Fresnel spheres (Feature 13) */
  enableSpheres?: boolean;
  /** Toggle for 3D Quadratic Bezier twin splines (Feature 16) */
  enableSplines?: boolean;
  /** Toggle for automatic turntable rotation */
  autoRotate?: boolean;
  /** Callback when auto-rotation should change (e.g. user manually moves camera) */
  onAutoRotateChange?: (autoRotate: boolean) => void;
  /** Stem body color (hex) */
  stemColor?: string;
  /** Layout transition duration in seconds (default: 2.8) */
  transitionDuration?: number;
  /** Optional toggle for performance stats HUD */
  showStats?: boolean;
  /** Optional custom initial camera position [x, y, z] */
  initialCameraPosition?: [number, number, number];
  /** Translucent cloud opacity for standard wines (< 94 points). Default: 0.40 */
  cloudOpacity?: number;
  /** Rating score threshold for HDR emissive bloom. Default: 94.0 */
  glowThreshold?: number;
  /** Sensitivity multiplier for magnetic click & hover raycasting. Default: 1.5 */
  clickSensitivity?: number;
  /** Whether standard wines write to depth buffer (false = Volumetric Nebula, true = Crystal Glass). Default: false */
  cloudDepthWrite?: boolean;
  /** Optional children for composition */
  children?: React.ReactNode;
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
 * In InstancedWines, premier wines have emissive boost pushing fragment luminance into HDR (> 0.85 - 1.6).
 * By setting luminanceThreshold = 0.85 with smoothing = 0.20, high-scoring wines trigger the bloom pass,
 * while standard wines (< 92 points) and background elements remain pin-sharp without bloom.
 */
interface SelectiveBloomPassProps {
  enabled: boolean;
}

const SelectiveBloomPass: React.FC<SelectiveBloomPassProps> = ({ enabled }) => {
  if (!enabled) return null;

  return (
    <EffectComposer
      multisampling={0}        // 0 for high-performance mobile/integrated GPU compatibility
      enableNormalPass={false} // Bypasses unnecessary G-buffer depth/normal generation
    >
      <Bloom
        luminanceThreshold={0.85}   // Isolates HDR & boosted 92+ point wines
        luminanceSmoothing={0.20}   // Smooth natural knee falloff
        intensity={1.35}            // Sommelier luminous aura intensity
        mipmapBlur={true}           // Multi-scale gaussian pyramid blur for filmic glow
        radius={0.72}               // Tight, elegant glow radius
      />
    </EffectComposer>
  );
};

export const BUNCH_DEFAULT_CAM: [number, number, number] = [0, 25, 320];
export const BUNCH_DEFAULT_LOOKAT: [number, number, number] = [0, 15, 0];
export const GALAXY_DEFAULT_CAM: [number, number, number] = [0, 175, 230];
export const GALAXY_DEFAULT_LOOKAT: [number, number, number] = [0, 0, 0];

export interface CameraGlideTarget {
  pos: [number, number, number];
  lookAt: [number, number, number];
  id: number;
}

/**
 * Smoothly animates camera and OrbitControls target to focus on selected cluster or view vantage point
 */
interface ClusterCameraFocusProps {
  cameraFocusRequest?: { clusterId: number | null; timestamp: number } | null;
  cameraGlideTarget?: CameraGlideTarget | null;
  onCameraGlideArrived?: (id: number) => void;
  clusterCount: number;
  layoutMode: LayoutMode;
  autoRotate: boolean;
  onAutoRotateChange?: (autoRotate: boolean) => void;
  controlsRef: React.RefObject<OrbitControlsImpl | null>;
  initialCameraPosition: [number, number, number];
  onCameraReady?: () => void;
}

const ClusterCameraFocus: React.FC<ClusterCameraFocusProps> = ({
  cameraFocusRequest,
  cameraGlideTarget,
  onCameraGlideArrived,
  clusterCount,
  layoutMode,
  autoRotate,
  onAutoRotateChange,
  controlsRef,
  initialCameraPosition,
  onCameraReady,
}) => {
  const { camera } = useThree();
  const centers = useMemo(() => computeClusterCenters(clusterCount), [clusterCount]);
  const galaxyCentersFlat = useMemo(() => computeGalaxyCentersFlat(clusterCount), [clusterCount]);

  const targetCamPos = useRef<THREE.Vector3>(new THREE.Vector3(...initialCameraPosition));
  const targetLookAt = useRef<THREE.Vector3>(new THREE.Vector3(0, 0, 0));
  const isTransitioning = useRef<boolean>(false);
  const lastRequestId = useRef<number | null>(null);
  const lastGlideId = useRef<number | null>(null);
  const activeGlideId = useRef<number | null>(null);

  // Stop automated lerping immediately whenever the user interacts with the camera controls
  useEffect(() => {
    const controls = controlsRef.current;
    if (!controls) return;

    const handleUserInteraction = () => {
      // If user starts dragging/orbiting/zooming, immediately abort scripted transition
      // and pause auto-rotation so it doesn't fight the user's manual navigation
      isTransitioning.current = false;
      activeGlideId.current = null;
      onAutoRotateChange?.(false);
    };

    controls.addEventListener('start', handleUserInteraction);
    return () => {
      controls.removeEventListener('start', handleUserInteraction);
    };
  }, [controlsRef, onAutoRotateChange]);

  // Handle orchestrated 3-stage camera glide targets
  useEffect(() => {
    if (!cameraGlideTarget) return;
    if (cameraGlideTarget.id === lastGlideId.current) return;
    lastGlideId.current = cameraGlideTarget.id;
    activeGlideId.current = cameraGlideTarget.id;

    targetCamPos.current.set(...cameraGlideTarget.pos);
    targetLookAt.current.set(...cameraGlideTarget.lookAt);

    // If camera is already very close to target (within 1.2 units), complete immediately
    const distCam = camera.position.distanceTo(targetCamPos.current);
    const distLook = controlsRef.current ? controlsRef.current.target.distanceTo(targetLookAt.current) : 0;
    if (distCam < 1.2 && distLook < 1.2) {
      camera.position.copy(targetCamPos.current);
      if (controlsRef.current) {
        controlsRef.current.target.copy(targetLookAt.current);
        controlsRef.current.update();
        controlsRef.current.autoRotate = autoRotate;
      }
      isTransitioning.current = false;
      const arrivedId = cameraGlideTarget.id;
      activeGlideId.current = null;
      onCameraGlideArrived?.(arrivedId);
      return;
    }

    isTransitioning.current = true;
  }, [cameraGlideTarget, onCameraGlideArrived, camera, autoRotate]);

  // Handle explicit cluster click / reset requests
  useEffect(() => {
    if (!cameraFocusRequest) return;
    if (cameraFocusRequest.timestamp === lastRequestId.current) return;
    lastRequestId.current = cameraFocusRequest.timestamp;
    activeGlideId.current = null;

    const { clusterId } = cameraFocusRequest;

    if (clusterId !== null && clusterId !== undefined && clusterId >= 0 && clusterId < clusterCount) {
      let clusterPos: THREE.Vector3;
      let outwardDir: THREE.Vector3;

      if (layoutMode === 'galaxy') {
        const c3 = clusterId * 3;
        const gx = galaxyCentersFlat[c3 + 0];
        const gy = galaxyCentersFlat[c3 + 1];
        const gz = galaxyCentersFlat[c3 + 2];
        clusterPos = new THREE.Vector3(gx, gy, gz);
        targetLookAt.current.copy(clusterPos);

        outwardDir = new THREE.Vector3(gx, gy * 0.3 + 12.0, gz);
        if (outwardDir.lengthSq() < 0.1) outwardDir.set(0, 1, 1);
        outwardDir.normalize();

        targetCamPos.current.copy(clusterPos).addScaledVector(outwardDir, 65.0);
        targetCamPos.current.y += 18.0;
      } else {
        const c = centers[clusterId];
        clusterPos = new THREE.Vector3(c.x, c.y, c.z);
        targetLookAt.current.copy(clusterPos);

        // Position camera offset from cluster center with comfortable distance (75 units)
        const outwardDir = new THREE.Vector3(c.x, c.y * 0.4, c.z);
        if (outwardDir.lengthSq() < 0.1) outwardDir.set(0, 0, 1);
        outwardDir.normalize();

        targetCamPos.current.copy(clusterPos).addScaledVector(outwardDir, 75.0);
        targetCamPos.current.y += 12.0; // Gentle elevation for depth
      }

      isTransitioning.current = true;
    } else if (clusterId === null) {
      // Smoothly re-center camera to optimal overview vantage point
      if (layoutMode === 'galaxy') {
        targetLookAt.current.set(...GALAXY_DEFAULT_LOOKAT);
        targetCamPos.current.set(...GALAXY_DEFAULT_CAM);
      } else {
        targetLookAt.current.set(...BUNCH_DEFAULT_LOOKAT);
        targetCamPos.current.set(...BUNCH_DEFAULT_CAM);
      }
      isTransitioning.current = true;
    }
  }, [cameraFocusRequest, centers, galaxyCentersFlat, clusterCount, layoutMode]);

  useFrame((_, delta) => {
    if (!isTransitioning.current) return;

    // Temporarily pause auto-rotation while smoothly transitioning camera
    if (controlsRef.current && controlsRef.current.autoRotate) {
      controlsRef.current.autoRotate = false;
    }

    // Smooth exponential damping lerp (independent of framerate)
    const t = 1.0 - Math.exp(-delta * 4.2);

    camera.position.lerp(targetCamPos.current, t);

    if (controlsRef.current) {
      controlsRef.current.target.lerp(targetLookAt.current, t);
      controlsRef.current.update();
    }

    // Check convergence to complete camera glide and notify that camera is ready
    const distCam = camera.position.distanceTo(targetCamPos.current);
    const distLook = controlsRef.current ? controlsRef.current.target.distanceTo(targetLookAt.current) : 0;
    if (distCam < 0.8 && distLook < 0.8) {
      camera.position.copy(targetCamPos.current);
      if (controlsRef.current) {
        controlsRef.current.target.copy(targetLookAt.current);
        controlsRef.current.update();
        controlsRef.current.autoRotate = autoRotate;
      }
      isTransitioning.current = false;
      if (activeGlideId.current !== null) {
        const id = activeGlideId.current;
        activeGlideId.current = null;
        onCameraGlideArrived?.(id);
      }
      onCameraReady?.();
    }
  });

  return null;
};

/**
 * Layout Transition Director
 * Synchronizes layout transition clock (0.0: galaxy, 1.0: grape bunch) across
 * InstancedWines, GrapeStem, and ClusterSpheres at 60 FPS.
 * Waits for the camera to smoothly glide to position before triggering vertex morphing.
 */
interface LayoutTransitionDirectorProps {
  layoutMode: LayoutMode;
  transitionDuration?: number;
  canStartTransition?: boolean;
  onProgressUpdate: (progress: number) => void;
  onTransitionThreshold?: () => void;
  onTransitionComplete?: () => void;
}

const LayoutTransitionDirector: React.FC<LayoutTransitionDirectorProps> = ({
  layoutMode,
  transitionDuration = 3.0,
  canStartTransition = true,
  onProgressUpdate,
  onTransitionThreshold,
  onTransitionComplete,
}) => {
  const currentProgress = useRef(layoutMode === 'galaxy' ? 0.0 : 1.0);
  const targetProgress = layoutMode === 'galaxy' ? 0.0 : 1.0;

  // Track animation state
  const animState = useRef<{
    startVal: number;
    targetVal: number;
    elapsed: number;
    duration: number;
    active: boolean;
    thresholdFired: boolean;
  }>({
    startVal: currentProgress.current,
    targetVal: targetProgress,
    elapsed: 0,
    duration: transitionDuration,
    active: false,
    thresholdFired: false,
  });

  // When layoutMode changes or targetVal doesn't match targetProgress, wait for camera readiness
  useEffect(() => {
    if (!canStartTransition) return;
    const current = currentProgress.current;
    if (Math.abs(current - targetProgress) > 0.0001) {
      // Scale duration proportionally if transition was reversed mid-flight
      const distanceFraction = Math.abs(targetProgress - current);
      animState.current = {
        startVal: current,
        targetVal: targetProgress,
        elapsed: 0,
        duration: Math.max(0.2, transitionDuration * distanceFraction),
        active: true,
        thresholdFired: false,
      };
    }
  }, [layoutMode, targetProgress, transitionDuration, canStartTransition]);

  useFrame((_, delta) => {
    if (!animState.current.active) return;

    animState.current.elapsed += delta;
    const { startVal, targetVal, elapsed, duration } = animState.current;
    const linearT = Math.min(1.0, elapsed / duration);

    // Threshold fired when layout animation is ~72% complete (clusters settling into place)
    // Triggers Stage 3: Camera smoothly gliding to the next view's default perspective
    if (linearT >= 0.72 && !animState.current.thresholdFired) {
      animState.current.thresholdFired = true;
      onTransitionThreshold?.();
    }

    // Smooth cubic in-out easing
    const easedT =
      linearT < 0.5
        ? 4 * linearT * linearT * linearT
        : 1 - Math.pow(-2 * linearT + 2, 3) / 2;

    const next = startVal + (targetVal - startVal) * easedT;
    currentProgress.current = next;
    onProgressUpdate(next);

    if (linearT >= 1.0) {
      currentProgress.current = targetVal;
      onProgressUpdate(targetVal);
      animState.current.active = false;
      onTransitionComplete?.();
    }
  });

  return null;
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
  filterState = DEFAULT_FILTER_STATE,
  layoutMode = 'bunch',
  hoveredWineId = null,
  selectedWineId = null,
  onHoverWine,
  onSelectWine,
  selectedClusterId = null,
  cameraFocusRequest = null,
  onSelectCluster,
  onCtrlClickCluster,
  colorMode = 'cluster',
  enableBloom = true,
  enableSpheres = true,
  enableSplines = true,
  autoRotate = true,
  onAutoRotateChange,
  stemColor,
  transitionDuration = 3.0,
  showStats = false,
  // Baseline vertical frustum coverage: initialCameraPosition = [0, 25, 320]
  initialCameraPosition = [0, 25, 320],
  cloudOpacity = 0.40,
  glowThreshold = 94.0,
  clickSensitivity = 1.5,
  cloudDepthWrite = false,
  children,
}) => {
  // Cluster count and metadata
  const clusterCount = dataset?.header?.clusterCount ?? dataset?.meta?.clusters?.length ?? 10;
  const clustersMeta = dataset?.meta?.clusters ?? [];

  // Drag interaction guard to prevent hover thrashing and ghost clicks during camera orbits
  const isOrbitingRef = useRef(false);

  // Reference to OrbitControls for smooth camera animations
  const controlsRef = useRef<OrbitControlsImpl | null>(null);

  // 3-Stage Layout & Camera Transition Orchestrator:
  // Step 1: When view changes, freeze layout morphing and smoothly glide camera to the CURRENT view's default overview.
  // Step 2: As soon as camera arrives, start layout morphing (clusters assemble/disperse, stem draws/retracts).
  // Step 3: When layout reaches ~72% (clusters settling into place), smoothly glide camera to the NEXT view's default overview.
  const [canStartLayoutTransition, setCanStartLayoutTransition] = useState<boolean>(true);
  const [cameraGlideTarget, setCameraGlideTarget] = useState<CameraGlideTarget | null>(null);

  const prevLayoutModeRef = useRef<LayoutMode>(layoutMode);
  const step1TargetIdRef = useRef<number>(0);
  const step3TargetIdRef = useRef<number>(0);

  useEffect(() => {
    // Only trigger sequence if layoutMode genuinely switches
    if (layoutMode === prevLayoutModeRef.current) return;
    const fromMode = prevLayoutModeRef.current;
    prevLayoutModeRef.current = layoutMode;

    // STEP 1: Freeze layout morphing, glide camera smoothly to CURRENT view's default overview
    setCanStartLayoutTransition(false);
    const fromPos = fromMode === 'galaxy' ? GALAXY_DEFAULT_CAM : BUNCH_DEFAULT_CAM;
    const fromLook = fromMode === 'galaxy' ? GALAXY_DEFAULT_LOOKAT : BUNCH_DEFAULT_LOOKAT;
    const id = Date.now();
    step1TargetIdRef.current = id;
    setCameraGlideTarget({ pos: fromPos, lookAt: fromLook, id });
  }, [layoutMode]);

  const handleCameraGlideArrived = React.useCallback((id: number) => {
    if (id === step1TargetIdRef.current) {
      // Arrived at current view default vantage point -> trigger STEP 2: start layout morphing!
      setCanStartLayoutTransition(true);
    } else if (id === step3TargetIdRef.current) {
      // Arrived at next view default vantage point -> 3-stage sequence complete!
      setCameraGlideTarget(null);
    }
  }, []);

  const handleTransitionThreshold = React.useCallback(() => {
    // Layout morph reached ~72% (clusters almost settled) -> trigger STEP 3: glide camera to next view's default!
    const toPos = layoutMode === 'galaxy' ? GALAXY_DEFAULT_CAM : BUNCH_DEFAULT_CAM;
    const toLook = layoutMode === 'galaxy' ? GALAXY_DEFAULT_LOOKAT : BUNCH_DEFAULT_LOOKAT;
    const id = Date.now() + 1;
    step3TargetIdRef.current = id;
    setCameraGlideTarget({ pos: toPos, lookAt: toLook, id });
  }, [layoutMode]);

  // Imperatively keep OrbitControls.autoRotate strictly in sync with autoRotate prop
  useEffect(() => {
    if (controlsRef.current) {
      controlsRef.current.autoRotate = autoRotate;
    }
  }, [autoRotate]);

  // Store precomputed 3D world positions shared by InstancedWines for NeighborSplines
  const [worldPositions, setWorldPositions] = useState<Float32Array | null>(null);

  // Synchronized 60 FPS layout transition progress (0.0: galaxy, 1.0: grape bunch)
  const [transitionProgress, setTransitionProgress] = useState<number>(layoutMode === 'galaxy' ? 0.0 : 1.0);

  // Staged Choreography:
  // 1. Cluster / Wine Spatial Morphing:
  //    From Galaxy (0.0) -> Grape Bunch: wines move first (0.0 -> 0.52) and settle into position.
  //    In reverse (Grape Bunch -> Galaxy): clusters remain stationary while the stem retracts,
  //    and ONLY begin dispersing into the galaxy after the stem has completely disappeared (tau <= 0.50).
  const clusterMorphProgress = 1.0 - Math.max(0, Math.min(1, transitionProgress / 0.52));

  // 2. Organic Vine Stem Drawing:
  //    Stem only starts drawing after clusters are nearly in place (tau >= 0.48 -> 1.0).
  //    In reverse, stem retracts and disappears first (1.0 -> 0.48).
  const stemProgress = Math.max(0, Math.min(1, (transitionProgress - 0.48) / (1.0 - 0.48)));

  // Active wine record index (hovered takes precedence, then selected)
  const activeWineId = hoveredWineId ?? selectedWineId;

  // Region country lookup array for instant O(1) indexed check
  const regionCountryMap = useMemo(() => {
    if (!dataset?.meta?.regions) return [];
    const count = dataset.meta.regions.length;
    const map: string[] = new Array(count);
    for (let i = 0; i < count; i++) {
      const r = dataset.meta.regions[i];
      map[r.id] = r.country;
    }
    return map;
  }, [dataset]);

  // Extract top-5 sensory twin neighbor indices from binary buffer
  // Only connect to twins that pass current filters!
  const activeNeighborIndices = useMemo(() => {
    if (activeWineId === null || activeWineId === undefined || !dataset?.neighbors) return null;
    const clusterIds = dataset.clusterIds ?? dataset.clusters;
    const regionIds = dataset.regionIds ?? dataset.regions;

    const filterCriteria = {
      scoreRange: filterState.scoreRange,
      priceRange: filterState.priceRange,
      selectedCluster: filterState.selectedClusterId,
      selectedRegion: filterState.selectedRegionId,
      selectedCountry: filterState.selectedCountry,
      selectedVariety: filterState.selectedVariety,
      selectedAroma: filterState.selectedAroma,
      regionCountryMap,
      wines: dataset.meta?.wines,
    };

    // If active wine itself is outside the active filter, do not draw splines
    if (
      !isInstanceVisible(
        activeWineId,
        dataset.scores,
        dataset.prices,
        clusterIds,
        regionIds,
        filterCriteria
      )
    ) {
      return null;
    }

    const k = dataset.header?.kNeighbors ?? 5;
    const base = activeWineId * k;
    const indices: number[] = [];
    for (let m = 0; m < k; m++) {
      const neighborId = dataset.neighbors[base + m];
      if (
        neighborId !== undefined &&
        neighborId >= 0 &&
        neighborId < (dataset.header?.recordCount ?? dataset.scores.length)
      ) {
        // Check if the neighbor wine satisfies the current active filter
        if (
          isInstanceVisible(
            neighborId,
            dataset.scores,
            dataset.prices,
            clusterIds,
            regionIds,
            filterCriteria
          )
        ) {
          indices.push(neighborId);
        }
      }
    }
    return indices;
  }, [activeWineId, dataset, filterState]);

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

        {/* Camera OrbitControls with damping physics and drag guards */}
        <OrbitControls
          ref={controlsRef}
          enableDamping={true}
          dampingFactor={0.06}
          rotateSpeed={0.75}
          zoomSpeed={0.9}
          panSpeed={0.6}
          minDistance={15.0}    // Prevents clipping into individual nodes
          maxDistance={550.0}   // Prevents zooming out beyond visibility
          maxPolarAngle={Math.PI * 0.95} // Allows viewing from top, side, and below
          target={[0, 0, 0]}    // Focus rotation around grape bunch center
          autoRotate={autoRotate}
          autoRotateSpeed={0.6}
          onStart={() => {
            isOrbitingRef.current = true;
          }}
          onEnd={() => {
            setTimeout(() => {
              isOrbitingRef.current = false;
            }, 120);
          }}
        />

        {/* Smooth camera focus on selected cluster or orchestrated view vantage point */}
        <ClusterCameraFocus
          cameraFocusRequest={cameraFocusRequest}
          cameraGlideTarget={cameraGlideTarget}
          onCameraGlideArrived={handleCameraGlideArrived}
          clusterCount={clusterCount}
          layoutMode={layoutMode}
          autoRotate={autoRotate}
          onAutoRotateChange={onAutoRotateChange}
          controlsRef={controlsRef}
          initialCameraPosition={initialCameraPosition}
          onCameraReady={() => setCanStartLayoutTransition(true)}
        />

        {/* Synchronized 60 FPS layout transition director (Galaxy <-> Grape Bunch) */}
        <LayoutTransitionDirector
          layoutMode={layoutMode}
          transitionDuration={transitionDuration}
          canStartTransition={canStartLayoutTransition}
          onProgressUpdate={setTransitionProgress}
          onTransitionThreshold={handleTransitionThreshold}
        />

        <Suspense fallback={<SceneLoadingIndicator />}>
          {/* GrapeStem remains mounted in VRAM; draws/retracts via GPU shaders */}
          <GrapeStem
            clusterCount={clusterCount}
            color={stemColor}
            transitionProgress={stemProgress}
          />

          {/* Feature 10 & 18: 130k Instanced Mesh with GPU Uniform Filtering */}
          {dataset && (
            <InstancedWines
              dataset={{
                recordCount: dataset.header?.recordCount ?? dataset.scores.length,
                clusterCount,
                positions: dataset.positions,
                scores: dataset.scores,
                prices: dataset.prices,
                clusterIds: dataset.clusterIds ?? dataset.clusters,
                regionIds: dataset.regionIds ?? dataset.regions,
                neighbors: dataset.neighbors,
              }}
              regionsMeta={dataset.meta?.regions}
              clustersMeta={clustersMeta}
              filterState={{
                scoreRange: filterState.scoreRange,
                priceRange: filterState.priceRange,
                selectedCluster: selectedClusterId ?? filterState.selectedClusterId,
                selectedRegion: filterState.selectedRegionId,
                selectedCountry: filterState.selectedCountry,
                selectedVariety: filterState.selectedVariety,
                selectedAroma: filterState.selectedAroma,
                wines: dataset.meta?.wines,
              }}
              hoveredIndex={activeWineId}
              neighborIndices={activeNeighborIndices}
              colorMode={colorMode}
              layoutMode={layoutMode}
              layoutProgress={clusterMorphProgress}
              isOrbitingRef={isOrbitingRef}
              onHover={onHoverWine}
              onClick={onSelectWine}
              onCtrlClickCluster={onCtrlClickCluster}
              onWorldPositionsReady={setWorldPositions}
              cloudOpacity={cloudOpacity}
              glowThreshold={glowThreshold}
              clickSensitivity={clickSensitivity}
              cloudDepthWrite={cloudDepthWrite}
            />
          )}

          {/* Feature 16: Outward-arched 3D Quadratic Bezier Splines to 5 sensory twins */}
          {enableSplines && worldPositions && (
            <NeighborSplines
              hoveredIndex={activeWineId}
              neighborIndices={activeNeighborIndices}
              worldPositions={worldPositions}
              visible={enableSplines}
              archHeight={18.0}
            />
          )}

          {/* Feature 13: Cluster Boundary Fresnel Spheres */}
          {enableSpheres && (
            <ClusterSpheres
              clusterCount={clusterCount}
              clustersMeta={clustersMeta}
              selectedCluster={selectedClusterId ?? filterState.selectedClusterId}
              onSelectCluster={onSelectCluster}
              onCtrlClickCluster={onCtrlClickCluster}
              visible={enableSpheres}
              transitionProgress={stemProgress}
              radius={24.0}
              showLabels={stemProgress > 0.5}
            />
          )}

          {children}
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
