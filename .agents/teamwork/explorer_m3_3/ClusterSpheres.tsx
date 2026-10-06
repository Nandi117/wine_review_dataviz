import React, { useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import { Html } from '@react-three/drei';

/**
 * Cluster Metadata interface matching frontend/src/types/wine.ts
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

export interface ClusterCenter {
  id: number;
  x: number;
  y: number;
  z: number;
}

/**
 * Mathematically derived cluster centers according to Generalized Fibonacci Conical Spiral
 * Contract from PROJECT.md:
 *   H = 200.0, R_top = 85.0, R_bottom = 12.0, gamma = 0.85, theta = 137.5077 deg
 *   t_c = (c + 0.5) / k
 *   Y_c = -H / 2 + t_c * H
 *   R_c = R_bottom + t_c^0.85 * (R_top - R_bottom)
 *   theta_c = c * 137.5077 * (PI / 180)
 *   C_c = (R_c * cos(theta_c), Y_c, R_c * sin(theta_c))
 */
export function computeClusterCenters(k: number): ClusterCenter[] {
  const H = 200.0;
  const R_top = 85.0;
  const R_bottom = 12.0;
  const gamma = 0.85;
  const thetaStep = 137.5077 * (Math.PI / 180.0);

  const centers: ClusterCenter[] = [];
  for (let c = 0; c < k; c++) {
    const t_c = (c + 0.5) / k;
    const Y_c = -H / 2.0 + t_c * H;
    const R_c = R_bottom + Math.pow(t_c, gamma) * (R_top - R_bottom);
    const theta_c = c * thetaStep;
    centers.push({
      id: c,
      x: R_c * Math.cos(theta_c),
      y: Y_c,
      z: R_c * Math.sin(theta_c),
    });
  }
  return centers;
}

/**
 * Sommelier Theme Color Palette indexed by cluster ID.
 * Rich wine hues reflecting distinct varietal and terroir profiles.
 */
export const SOMMELIER_CLUSTER_COLORS: string[] = [
  '#722F37', // 0: Deep Bordeaux / Cabernet Ruby
  '#8B1E3F', // 1: Pinot Noir Garnet / Burgundy
  '#E5C158', // 2: Chardonnay Gold
  '#C5D86D', // 3: Crisp Sauvignon / Lime Straw
  '#F4E0A5', // 4: Champagne Pale Straw
  '#581845', // 5: Syrah Dark Plum / Blackberry
  '#9C413D', // 6: Oaked Rioja Brick Red
  '#E88E9B', // 7: Provencal Rosé Salmon
  '#6B2D5C', // 8: Vintage Blend Violet
  '#B8860B', // 9: Oaked Chardonnay / Tawny Amber
  '#4A0E17', // 10: Argentine Malbec
  '#A0522D', // 11: Earthy Nebbiolo
  '#DDA0DD', // 12: Viognier Lilac
  '#800000', // 13: Zinfandel Maroon
  '#CD853F', // 14: Aged Tawny Port
  '#BC8F8F', // 15: Blush Pinot Grigio
  '#B22222', // 16: Sangiovese Scarlet
  '#DAA520', // 17: Golden Semillon
  '#483D8B', // 18: Barossa Shiraz
  '#8B4513', // 19: French Oak Cask
];

/**
 * High-performance Fresnel Edge-Glow Vertex Shader.
 * Transforms normals and view vector to camera/view space.
 */
const FRESNEL_VERTEX_SHADER = /* glsl */ `
  varying vec3 vNormal;
  varying vec3 vViewPosition;

  void main() {
    // Surface normal in camera/view space
    vNormal = normalize(normalMatrix * normal);
    // Vertex position in camera/view space
    vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
    vViewPosition = -mvPosition.xyz;
    gl_Position = projectionMatrix * mvPosition;
  }
`;

/**
 * Fresnel Edge-Glow Fragment Shader.
 * - Center facing camera has near-zero opacity (points inside remain completely crisp).
 * - Silhouette grazing rim produces vibrant, luminous sommelier edge glow.
 * - Interactive pulse when selected or hovered.
 */
const FRESNEL_FRAGMENT_SHADER = /* glsl */ `
  uniform vec3 uColor;
  uniform float uBaseAlpha;
  uniform float uFresnelAlpha;
  uniform float uFresnelPower;
  uniform float uGlowIntensity;
  uniform float uSelected;
  uniform float uHovered;
  uniform float uTime;

  varying vec3 vNormal;
  varying vec3 vViewPosition;

  void main() {
    vec3 normal = normalize(vNormal);
    vec3 viewDir = normalize(vViewPosition);

    // Grazing angle falloff
    float NdotV = clamp(dot(normal, viewDir), 0.0, 1.0);
    float fresnel = pow(1.0 - NdotV, uFresnelPower);

    // Subtle rhythmic pulse for active cluster
    float pulse = 1.0;
    if (uSelected > 0.5) {
      pulse = 1.0 + 0.18 * sin(uTime * 3.5);
    } else if (uHovered > 0.5) {
      pulse = 1.0 + 0.10 * sin(uTime * 4.0);
    }

    // Alpha blending: nearly clear interior, luminous rim
    float alpha = uBaseAlpha + fresnel * uFresnelAlpha * pulse;
    if (uSelected > 0.5) {
      alpha = min(alpha * 1.5 + 0.12, 0.95);
    } else if (uHovered > 0.5) {
      alpha = min(alpha * 1.25 + 0.05, 0.85);
    }

    // Color boosting for glow
    vec3 finalColor = uColor * (1.0 + fresnel * uGlowIntensity * pulse);
    if (uSelected > 0.5) {
      // Warm golden sheen blend when actively selected
      finalColor = mix(finalColor, vec3(1.0, 0.92, 0.75), 0.35);
    }

    gl_FragColor = vec4(finalColor, clamp(alpha, 0.0, 1.0));
  }
`;

interface SingleClusterSphereProps {
  center: ClusterCenter;
  colorHex: string;
  radius: number;
  meta?: ClusterMeta;
  isSelected: boolean;
  isHovered: boolean;
  onSelect: (id: number) => void;
  onHover: (id: number | null) => void;
  showLabels: boolean;
  sharedGeometry: THREE.SphereGeometry;
}

/**
 * Individual Cluster Fresnel Sphere Item
 */
const SingleClusterSphere: React.FC<SingleClusterSphereProps> = ({
  center,
  colorHex,
  radius,
  meta,
  isSelected,
  isHovered,
  onSelect,
  onHover,
  showLabels,
  sharedGeometry,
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
      uTime: { value: 0.0 },
    };
  }, [colorHex]);

  // Synchronize state changes to uniforms without recreating material
  if (uniforms.uSelected.value !== (isSelected ? 1.0 : 0.0)) {
    uniforms.uSelected.value = isSelected ? 1.0 : 0.0;
  }
  if (uniforms.uHovered.value !== (isHovered ? 1.0 : 0.0)) {
    uniforms.uHovered.value = isHovered ? 1.0 : 0.0;
  }

  // Update time uniform for animated breathing glow
  useFrame((state) => {
    if (materialRef.current) {
      materialRef.current.uniforms.uTime.value = state.clock.elapsedTime;
    }
  });

  return (
    <group position={[center.x, center.y, center.z]}>
      <mesh
        geometry={sharedGeometry}
        renderOrder={2} // Render after opaque geometry to blend cleanly
        onClick={(e) => {
          e.stopPropagation();
          onSelect(center.id);
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          onHover(center.id);
        }}
        onPointerOut={() => {
          onHover(null);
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
          side={THREE.DoubleSide}
        />
      </mesh>

      {/* Sommelier Cluster 3D HUD Badge (Billboard HTML) */}
      {showLabels && (isHovered || isSelected) && (
        <Html
          position={[0, radius + 4.0, 0]}
          center
          distanceFactor={280}
          zIndexRange={[100, 0]}
        >
          <div
            style={{
              backgroundColor: 'rgba(15, 10, 20, 0.88)',
              backdropFilter: 'blur(8px)',
              border: `1px solid ${isSelected ? '#e5c158' : colorHex}`,
              boxShadow: `0 0 16px ${colorHex}55`,
              borderRadius: '8px',
              padding: '6px 12px',
              color: '#ffffff',
              fontFamily: 'Inter, system-ui, sans-serif',
              fontSize: '11px',
              pointerEvents: 'auto',
              cursor: 'pointer',
              whiteSpace: 'nowrap',
              transform: 'scale(1)',
              transition: 'all 0.15s ease-out',
            }}
            onClick={(e) => {
              e.stopPropagation();
              onSelect(center.id);
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span
                style={{
                  width: '8px',
                  height: '8px',
                  borderRadius: '50%',
                  backgroundColor: colorHex,
                  display: 'inline-block',
                }}
              />
              <strong style={{ fontSize: '12px', letterSpacing: '0.02em' }}>
                Cluster #{center.id} {meta?.title ? `• ${meta.title}` : ''}
              </strong>
            </div>
            {meta && (
              <div
                style={{
                  marginTop: '3px',
                  fontSize: '10px',
                  color: '#d0c8d8',
                  display: 'flex',
                  gap: '8px',
                }}
              >
                <span>Variety: <strong>{meta.grape_variety_dominant || 'Mixed'}</strong></span>
                <span>Count: <strong>{meta.count?.toLocaleString() || 'N/A'}</strong></span>
                <span>Avg: <strong>{meta.avg_points?.toFixed(1) || 'N/A'} pts</strong></span>
              </div>
            )}
          </div>
        </Html>
      )}
    </group>
  );
};

export interface ClusterSpheresProps {
  clusterCount?: number;
  clustersMeta?: ClusterMeta[];
  selectedCluster?: number | null;
  onSelectCluster?: (clusterId: number | null) => void;
  visible?: boolean;
  radius?: number;
  showLabels?: boolean;
}

/**
 * Cluster Boundary Fresnel Spheres Component
 * Renders translucent sommelier boundary spheres located at each cluster center C_c
 * with radius R approx 24.0.
 */
export const ClusterSpheres: React.FC<ClusterSpheresProps> = ({
  clusterCount = 10,
  clustersMeta = [],
  selectedCluster = null,
  onSelectCluster,
  visible = true,
  radius = 24.0,
  showLabels = true,
}) => {
  const [hoveredCluster, setHoveredCluster] = useState<number | null>(null);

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
        const colorHex = SOMMELIER_CLUSTER_COLORS[center.id % SOMMELIER_CLUSTER_COLORS.length];
        const meta = clustersMeta.find((m) => m.id === center.id);
        const isSelected = selectedCluster === center.id;
        const isHovered = hoveredCluster === center.id;

        return (
          <SingleClusterSphere
            key={center.id}
            center={center}
            colorHex={colorHex}
            radius={radius}
            meta={meta}
            isSelected={isSelected}
            isHovered={isHovered}
            onSelect={(id) => {
              if (onSelectCluster) {
                onSelectCluster(selectedCluster === id ? null : id);
              }
            }}
            onHover={setHoveredCluster}
            showLabels={showLabels}
            sharedGeometry={sharedGeometry}
          />
        );
      })}
    </group>
  );
};

export default ClusterSpheres;
