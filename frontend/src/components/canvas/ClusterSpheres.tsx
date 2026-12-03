import React, { useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import type { ClusterMeta } from '../../types/wine';
import { computeClusterCenters, type ClusterCenter } from '../../math/conicalLayout';
import { SOMMELIER_CLUSTER_COLORS, getClusterAromaColor } from '../../utils/aromaColors';

export { SOMMELIER_CLUSTER_COLORS };

/**
 * High-performance Fresnel Edge-Glow Vertex Shader.
 * Transforms normals and view vector to camera/view space.
 * Supports organic bloom scaling via uGrowScale.
 */
export const FRESNEL_VERTEX_SHADER = /* glsl */ `
  uniform float uGrowScale;

  varying vec3 vNormal;
  varying vec3 vViewPosition;

  void main() {
    // Surface normal in camera/view space
    vNormal = normalize(normalMatrix * normal);
    
    // Scale vertex position for organic blooming transition
    vec3 scaledPos = position * uGrowScale;

    // Vertex position in camera/view space
    vec4 mvPosition = modelViewMatrix * vec4(scaledPos, 1.0);
    vViewPosition = -mvPosition.xyz;
    gl_Position = projectionMatrix * mvPosition;
  }
`;

/**
 * Fresnel Edge-Glow Fragment Shader.
 * - Center facing camera has near-zero opacity (points inside remain completely crisp).
 * - Silhouette grazing rim produces vibrant, luminous sommelier edge glow.
 * - Interactive pulse when selected or hovered.
 * - Multiplies opacity by uAlphaMultiplier for smooth fade-in/fade-out.
 */
export const FRESNEL_FRAGMENT_SHADER = /* glsl */ `
  uniform vec3 uColor;
  uniform float uBaseAlpha;
  uniform float uFresnelAlpha;
  uniform float uFresnelPower;
  uniform float uGlowIntensity;
  uniform float uSelected;
  uniform float uHovered;
  uniform float uTime;
  uniform float uAlphaMultiplier;

  varying vec3 vNormal;
  varying vec3 vViewPosition;

  void main() {
    if (uAlphaMultiplier < 0.005) {
      discard;
    }

    vec3 normal = normalize(vNormal);
    vec3 viewDir = normalize(vViewPosition);

    // Grazing angle falloff
    float NdotV = clamp(abs(dot(normal, viewDir)), 0.0, 1.0);
    float fresnel = pow(1.0 - NdotV, uFresnelPower);

    // Subtle rhythmic pulse for active cluster
    float pulse = 1.0;
    if (uSelected > 0.5) {
      pulse = 1.0 + 0.12 * sin(uTime * 3.0);
    } else if (uHovered > 0.5) {
      pulse = 1.0 + 0.10 * sin(uTime * 4.0);
    }

    // Alpha blending:
    // When selected / in focus, keep the interior facing the camera crystal clear
    // so the individual review nodes inside are 100% visible with zero cloudy haze!
    // Only illuminate the outer grazing rim to delineate cluster boundaries.
    float baseAlpha = (uSelected > 0.5) ? 0.015 : uBaseAlpha;
    float rimAlpha = (uSelected > 0.5) ? (uFresnelAlpha * 1.15) : uFresnelAlpha;
    float alpha = (baseAlpha + fresnel * rimAlpha * pulse) * uAlphaMultiplier;

    // Color boosting for glow:
    // Maintain authentic sommelier aroma color without shifting or washing out to golden sheen
    float glowBoost = (uSelected > 0.5) ? (uGlowIntensity * 1.25) : uGlowIntensity;
    vec3 finalColor = uColor * (1.0 + fresnel * glowBoost * pulse);

    gl_FragColor = vec4(finalColor, clamp(alpha, 0.0, 1.0));
  }
`;

interface SingleClusterSphereProps {
  center: ClusterCenter;
  colorHex: string;
  isSelected: boolean;
  isHovered: boolean;
  sharedGeometry: THREE.SphereGeometry;
  growScale: number;
  alphaMultiplier: number;
  onCtrlClick?: () => void;
}

/**
 * Individual Cluster Fresnel Sphere Item
 */
const SingleClusterSphere: React.FC<SingleClusterSphereProps> = ({
  center,
  colorHex,
  isSelected,
  isHovered,
  sharedGeometry,
  growScale,
  alphaMultiplier,
  onCtrlClick,
}) => {
  const materialRef = useRef<THREE.ShaderMaterial>(null);

  // Setup custom ShaderMaterial with uniforms
  const uniforms = useMemo(() => {
    return {
      uColor: { value: new THREE.Color(colorHex) },
      uBaseAlpha: { value: 0.035 },      // Barely perceptible internal volume haze
      uFresnelAlpha: { value: 0.65 },    // Luminous silhouette rim opacity
      uFresnelPower: { value: 2.8 },     // Sharp, tight edge curve
      uGlowIntensity: { value: 1.8 },    // Rim radiance factor
      uSelected: { value: isSelected ? 1.0 : 0.0 },
      uHovered: { value: isHovered ? 1.0 : 0.0 },
      uGrowScale: { value: growScale },
      uAlphaMultiplier: { value: alphaMultiplier },
      uTime: { value: 0.0 },
    };
  }, [colorHex]);

  // Synchronize dynamic uniform values
  if (materialRef.current) {
    materialRef.current.uniforms.uGrowScale.value = growScale;
    materialRef.current.uniforms.uAlphaMultiplier.value = alphaMultiplier;
    if (materialRef.current.uniforms.uSelected.value !== (isSelected ? 1.0 : 0.0)) {
      materialRef.current.uniforms.uSelected.value = isSelected ? 1.0 : 0.0;
    }
    if (materialRef.current.uniforms.uHovered.value !== (isHovered ? 1.0 : 0.0)) {
      materialRef.current.uniforms.uHovered.value = isHovered ? 1.0 : 0.0;
    }
  }

  // Update time uniform for animated breathing glow
  useFrame((state) => {
    if (materialRef.current) {
      materialRef.current.uniforms.uTime.value = state.clock.elapsedTime;
    }
  });

  // Skip rendering if completely collapsed
  const isHidden = alphaMultiplier <= 0.001 || growScale <= 0.001;

  return (
    <group position={[center.x, center.y, center.z]} visible={!isHidden}>
      <mesh
        geometry={sharedGeometry}
        renderOrder={2} // Render after opaque geometry to blend cleanly
        onClick={(e) => {
          if (e.ctrlKey || e.metaKey) {
            e.stopPropagation();
            onCtrlClick?.();
          }
          // Normal click without Ctrl: do NOT stop propagation so it passes through to individual wines!
        }}
      >
        <shaderMaterial
          ref={materialRef}
          vertexShader={FRESNEL_VERTEX_SHADER}
          fragmentShader={FRESNEL_FRAGMENT_SHADER}
          uniforms={uniforms}
          transparent={true}
          depthWrite={false} // CRITICAL: Prevents occluding 130k instanced points inside!
          blending={THREE.AdditiveBlending}
          side={THREE.FrontSide}
        />
      </mesh>
    </group>
  );
};

export interface ClusterSpheresProps {
  clusterCount?: number;
  clustersMeta?: ClusterMeta[];
  selectedCluster?: number | null;
  onSelectCluster?: (clusterId: number | null) => void;
  onCtrlClickCluster?: (clusterId: number) => void;
  visible?: boolean;
  radius?: number;
  showLabels?: boolean;
  /** Layout transition progress (0.0: galaxy, 1.0: grape bunch). Default: 1.0 */
  transitionProgress?: number;
}

/**
 * Cluster Boundary Fresnel Spheres Component
 * Renders translucent sommelier boundary spheres located at each cluster center C_c
 * with radius R approx 24.0.
 * Supports organic bloom expansion synchronized with the stem growth sequence.
 */
export const ClusterSpheres: React.FC<ClusterSpheresProps> = ({
  clusterCount = 10,
  clustersMeta = [],
  selectedCluster = null,
  onSelectCluster,
  onCtrlClickCluster,
  visible = true,
  radius = 24.0,
  transitionProgress = 1.0,
}) => {
  // Derive cluster centers C_c
  const clusterCenters = useMemo(() => {
    const k = clustersMeta.length > 0 ? clustersMeta.length : clusterCount;
    return computeClusterCenters(k);
  }, [clustersMeta.length, clusterCount]);

  // Single shared SphereGeometry for all k clusters (32x32 segments = ultra-smooth silhouette)
  const sharedGeometry = useMemo(() => {
    return new THREE.SphereGeometry(radius, 32, 32);
  }, [radius]);

  if (!visible) return null;

  return (
    <group name="ClusterBoundaryFresnelSpheres">
      {clusterCenters.map((center) => {
        const meta = clustersMeta.find((c) => c.id === center.id) || clustersMeta[center.id];
        const colorHex = meta ? getClusterAromaColor(meta) : SOMMELIER_CLUSTER_COLORS[center.id % SOMMELIER_CLUSTER_COLORS.length];
        const isSelected = selectedCluster === center.id;

        // Attachment t-parameter along vertical height (130 to -80 = 210 units)
        const tAttach = Math.max(0, Math.min(1, (130 - center.y) / 210));
        
        // Sphere bloom window: begins when branch reaches cluster (tAttach * 0.25 + 0.35)
        const startThreshold = 0.35 + 0.25 * tAttach;
        const endThreshold = 0.65 + 0.35 * tAttach;
        
        const rawT = Math.max(0, Math.min(1, (transitionProgress - startThreshold) / Math.max(0.01, endThreshold - startThreshold)));
        // Smooth ease-out curve with gentle elastic feel
        const growScale = rawT * (2.0 - rawT); // smooth quad ease out
        const alphaMultiplier = Math.max(0, Math.min(1, rawT * 1.5));

        return (
          <SingleClusterSphere
            key={center.id}
            center={center}
            colorHex={colorHex}
            isSelected={isSelected}
            isHovered={false}
            sharedGeometry={sharedGeometry}
            growScale={growScale}
            alphaMultiplier={alphaMultiplier}
            onCtrlClick={() => {
              if (onCtrlClickCluster) {
                onCtrlClickCluster(center.id);
              } else if (onSelectCluster) {
                onSelectCluster(isSelected ? null : center.id);
              }
            }}
          />
        );
      })}
    </group>
  );
};

export default ClusterSpheres;
