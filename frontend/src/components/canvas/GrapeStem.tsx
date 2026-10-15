import React, { useMemo } from 'react';
import * as THREE from 'three';
import { computeClusterCenters } from '../../math/conicalLayout';

/**
 * Stem Growth Vertex Shader
 * Passes uv.x along the tube length (0.0 = start, 1.0 = end).
 * Scales radius to 0.0 beyond the growth cutoff for seamless geometry unrolling.
 */
export const STEM_GROWTH_VERTEX_SHADER = /* glsl */ `
  uniform float uDrawProgress;

  varying vec3 vNormal;
  varying vec3 vViewPosition;
  varying vec2 vUv;

  void main() {
    vUv = uv;
    vNormal = normalize(normalMatrix * normal);

    // If vertex lies beyond the draw progress, collapse its position
    // We add a tiny feather margin (0.02) to prevent geometric tearing
    float visibility = smoothstep(uv.x - 0.02, uv.x, uDrawProgress);
    vec3 animatedPos = position;
    if (uDrawProgress < uv.x) {
      animatedPos = position * visibility;
    }

    vec4 mvPosition = modelViewMatrix * vec4(animatedPos, 1.0);
    vViewPosition = -mvPosition.xyz;
    gl_Position = projectionMatrix * mvPosition;
  }
`;

/**
 * Stem Growth Fragment Shader
 * Discards fragments beyond uDrawProgress and produces the Fresnel vine edge-glow.
 */
export const STEM_GROWTH_FRAGMENT_SHADER = /* glsl */ `
  uniform vec3 uColor;
  uniform float uDrawProgress;
  uniform float uBaseAlpha;
  uniform float uFresnelAlpha;
  uniform float uFresnelPower;
  uniform float uGlowIntensity;
  uniform float uAlphaMultiplier;

  varying vec3 vNormal;
  varying vec3 vViewPosition;
  varying vec2 vUv;

  void main() {
    // Discard any part of the tube that hasn't grown yet
    if (vUv.x > uDrawProgress || uAlphaMultiplier < 0.005) {
      discard;
    }

    vec3 normal = normalize(vNormal);
    vec3 viewDir = normalize(vViewPosition);

    float NdotV = clamp(abs(dot(normal, viewDir)), 0.0, 1.0);
    float fresnel = pow(1.0 - NdotV, uFresnelPower);

    float alpha = (uBaseAlpha + fresnel * uFresnelAlpha) * uAlphaMultiplier;
    vec3 finalColor = uColor * (1.0 + fresnel * uGlowIntensity);

    gl_FragColor = vec4(finalColor, clamp(alpha, 0.0, 1.0));
  }
`;

/**
 * Cap & Sphere End Growth Shaders
 */
export const STEM_CAP_VERTEX_SHADER = /* glsl */ `
  uniform float uScale;

  varying vec3 vNormal;
  varying vec3 vViewPosition;

  void main() {
    vNormal = normalize(normalMatrix * normal);
    vec3 scaledPos = position * uScale;
    vec4 mvPosition = modelViewMatrix * vec4(scaledPos, 1.0);
    vViewPosition = -mvPosition.xyz;
    gl_Position = projectionMatrix * mvPosition;
  }
`;

export const STEM_CAP_FRAGMENT_SHADER = /* glsl */ `
  uniform vec3 uColor;
  uniform float uBaseAlpha;
  uniform float uFresnelAlpha;
  uniform float uFresnelPower;
  uniform float uGlowIntensity;
  uniform float uAlphaMultiplier;

  varying vec3 vNormal;
  varying vec3 vViewPosition;

  void main() {
    if (uAlphaMultiplier < 0.005) {
      discard;
    }

    vec3 normal = normalize(vNormal);
    vec3 viewDir = normalize(vViewPosition);

    float NdotV = clamp(abs(dot(normal, viewDir)), 0.0, 1.0);
    float fresnel = pow(1.0 - NdotV, uFresnelPower);

    float alpha = (uBaseAlpha + fresnel * uFresnelAlpha) * uAlphaMultiplier;
    vec3 finalColor = uColor * (1.0 + fresnel * uGlowIntensity);

    gl_FragColor = vec4(finalColor, clamp(alpha, 0.0, 1.0));
  }
`;

export interface GrapeStemProps {
  clusterCount?: number;
  /** Stem body color (hex). */
  color?: string;
  /** Layout transition progress (0.0: galaxy, 1.0: grape bunch). Default: 1.0 */
  transitionProgress?: number;
}

export const GrapeStem: React.FC<GrapeStemProps> = ({
  clusterCount = 10,
  color = '#3d4f2e',
  transitionProgress = 1.0,
}) => {
  const { trunkCurve, tailCurve, branchData, trunkStart, trunkEnd } = useMemo(() => {
    const centers = computeClusterCenters(clusterCount);

    // Main trunk from top to bottom
    const trunkPoints = [
      new THREE.Vector3(0, 130, 0),
      new THREE.Vector3(6, 80, 5),
      new THREE.Vector3(-8, 30, -4),
      new THREE.Vector3(5, -15, 7),
      new THREE.Vector3(-10, -80, -15),
    ];
    const trunkCurve = new THREE.CatmullRomCurve3(trunkPoints);

    // Branches
    const branchData = centers.map((center) => {
      const centerVec = new THREE.Vector3(center.x, center.y, center.z);
      // Map Y height to a t-parameter on the trunk curve (length in Y is 130 to -80 = 210)
      const tAttach = Math.max(0, Math.min(1, (130 - center.y) / 210));
      const start = trunkCurve.getPoint(tAttach);

      // Direction from cluster center outward towards attachment point on the trunk
      const dirToStart = new THREE.Vector3().subVectors(start, centerVec).normalize();

      // Branch curve extends cleanly into the cluster sphere (radius 24.0) to depth 21.5
      // This ensures the tube passes all the way through the cap with zero gap
      const targetInside = centerVec.clone().add(dirToStart.clone().multiplyScalar(21.5));

      const dist = start.distanceTo(targetInside);
      const control = new THREE.Vector3().addVectors(start, targetInside).multiplyScalar(0.5);
      control.addScaledVector(dirToStart, dist * 0.12);
      control.y -= dist * 0.18; // Natural grape bunch branch sag

      const curve = new THREE.QuadraticBezierCurve3(start, control, targetInside);

      // Tangent-aligned botanical receptacle cap:
      // Binary search along the curve near the end to locate the exact point where
      // the tube crosses the cluster sphere boundary (distance ~24.4 from centerVec).
      let low = 0.75, high = 1.0;
      for (let iter = 0; iter < 14; iter++) {
        const mid = (low + high) * 0.5;
        const d = curve.getPoint(mid).distanceTo(centerVec);
        if (d > 24.4) {
          low = mid;
        } else {
          high = mid;
        }
      }
      const tCap = (low + high) * 0.5;

      // Cap is placed precisely on the curve centerline
      const capPosition = curve.getPoint(tCap);
      const tubeTangent = curve.getTangent(tCap).normalize();

      // Orient cap cylinder axis along -tubeTangent (top neck faces back along tube, base faces cluster)
      const capQuaternion = new THREE.Quaternion().setFromUnitVectors(
        new THREE.Vector3(0, 1, 0),
        tubeTangent.clone().negate()
      );

      return { curve, tAttach, capPosition, capQuaternion };
    });

    // Tail extension below the trunk end
    const trunkEndPoint = trunkPoints[trunkPoints.length - 1];
    const endTangent = trunkCurve.getTangent(1);
    const tailCurve = new THREE.CubicBezierCurve3(
      trunkEndPoint.clone(),
      trunkEndPoint.clone().add(endTangent.multiplyScalar(8)),
      new THREE.Vector3(-14, -96, -20),
      new THREE.Vector3(-13, -104, -19)
    );

    return {
      trunkCurve,
      tailCurve,
      branchData,
      trunkStart: trunkPoints[0],
      trunkJoint: trunkEndPoint,
      trunkEnd: tailCurve.getPoint(1),
    };
  }, [clusterCount]);

  // Phase 1: Trunk draws from tau in [0.04, 0.50]
  const trunkStartTau = 0.04;
  const trunkEndTau = 0.50;
  const trunkProgress = Math.max(
    0,
    Math.min(1, (transitionProgress - trunkStartTau) / (trunkEndTau - trunkStartTau))
  );

  // Tail draws at the end of the trunk in [0.45, 0.60]
  const tailProgress = Math.max(0, Math.min(1, (transitionProgress - 0.45) / 0.15));

  // As transitionProgress approaches trunkStartTau (0.04), fade alpha smoothly to 0
  // so the top tip completely dissolves without leaving any floating stub
  const stemFade = Math.max(0, Math.min(1, (transitionProgress - trunkStartTau) / 0.12));

  // Trunk materials
  const trunkMaterial = useMemo(() => {
    return new THREE.ShaderMaterial({
      vertexShader: STEM_GROWTH_VERTEX_SHADER,
      fragmentShader: STEM_GROWTH_FRAGMENT_SHADER,
      uniforms: {
        uColor: { value: new THREE.Color(color) },
        uDrawProgress: { value: trunkProgress },
        uBaseAlpha: { value: 1.0 },
        uFresnelAlpha: { value: 0.0 },
        uFresnelPower: { value: 2.2 },
        uGlowIntensity: { value: 1.4 },
        uAlphaMultiplier: { value: stemFade },
      },
      transparent: true,
      depthWrite: true,
      blending: THREE.NormalBlending,
      side: THREE.FrontSide,
    });
  }, []);

  const tailMaterial = useMemo(() => {
    return new THREE.ShaderMaterial({
      vertexShader: STEM_GROWTH_VERTEX_SHADER,
      fragmentShader: STEM_GROWTH_FRAGMENT_SHADER,
      uniforms: {
        uColor: { value: new THREE.Color(color) },
        uDrawProgress: { value: tailProgress },
        uBaseAlpha: { value: 1.0 },
        uFresnelAlpha: { value: 0.0 },
        uFresnelPower: { value: 2.2 },
        uGlowIntensity: { value: 1.4 },
        uAlphaMultiplier: { value: stemFade },
      },
      transparent: true,
      depthWrite: true,
      blending: THREE.NormalBlending,
      side: THREE.FrontSide,
    });
  }, []);

  // Update trunk uniforms
  trunkMaterial.uniforms.uDrawProgress.value = trunkProgress;
  trunkMaterial.uniforms.uColor.value.set(color);
  trunkMaterial.uniforms.uAlphaMultiplier.value = stemFade;
  trunkMaterial.depthWrite = stemFade >= 0.95;

  tailMaterial.uniforms.uDrawProgress.value = tailProgress;
  tailMaterial.uniforms.uColor.value.set(color);
  tailMaterial.uniforms.uAlphaMultiplier.value = stemFade * tailProgress;
  tailMaterial.depthWrite = stemFade >= 0.95;

  // Unified cap material with matching unlit fresnel shader to ensure 100% color/lighting parity with stem
  const capMaterial = useMemo(() => {
    return new THREE.ShaderMaterial({
      vertexShader: STEM_CAP_VERTEX_SHADER,
      fragmentShader: STEM_CAP_FRAGMENT_SHADER,
      uniforms: {
        uColor: { value: new THREE.Color(color) },
        uScale: { value: 1.0 },
        uBaseAlpha: { value: 1.0 },
        uFresnelAlpha: { value: 0.0 },
        uFresnelPower: { value: 2.2 },
        uGlowIntensity: { value: 1.4 },
        uAlphaMultiplier: { value: stemFade },
      },
      transparent: true,
      depthWrite: true,
      blending: THREE.NormalBlending,
      side: THREE.DoubleSide,
    });
  }, []);

  capMaterial.uniforms.uColor.value.set(color);
  capMaterial.uniforms.uAlphaMultiplier.value = stemFade;
  capMaterial.depthWrite = stemFade >= 0.95;

  // Botanical flared receptacle cap geometry:
  // Narrow neck (radius 1.58) hugs the tube (radius 1.50) with zero gap
  // Flared base (radius 3.8) embeds flush into the cluster sphere
  const capGeometry = useMemo(() => new THREE.CylinderGeometry(1.58, 3.8, 2.6, 32), []);
  const trunkCapGeometry = useMemo(() => new THREE.SphereGeometry(4.5, 32, 32), []);

  // Top crown cap scales in with the trunk, but collapses early when retracting
  // (fully collapsed when trunkProgress <= 0.15) so no ball floats alone at the top
  const crownCapScale = Math.max(0, Math.min(1, (trunkProgress - 0.15) / 0.25)) * stemFade;
  const bottomCapScale = tailProgress >= 0.99 ? stemFade : 0.0;

  // Render individual branches with their own growth progress
  return (
    <group name="GrapeStem" visible={transitionProgress > trunkStartTau && stemFade > 0.001}>
      {/* Main Trunk */}
      <mesh material={trunkMaterial} renderOrder={1}>
        <tubeGeometry args={[trunkCurve, 128, 4.5, 32, false]} />
      </mesh>

      {/* Trunk tail extension */}
      <mesh material={tailMaterial} renderOrder={1}>
        <tubeGeometry args={[tailCurve, 64, 4.5, 32, false]} />
      </mesh>

      {/* Trunk Rounded Ends */}
      {crownCapScale > 0.001 && (
        <mesh
          geometry={trunkCapGeometry}
          position={trunkStart}
          scale={[crownCapScale, crownCapScale, crownCapScale]}
          renderOrder={1}
          material={capMaterial}
        />
      )}

      {bottomCapScale > 0.001 && (
        <mesh
          geometry={trunkCapGeometry}
          position={trunkEnd}
          scale={[bottomCapScale, bottomCapScale, bottomCapScale]}
          renderOrder={1}
          material={capMaterial}
        />
      )}

      {/* Branches and Receptacle Caps */}
      {branchData.map((data, index) => {
        // Phase 2: Branch sprouts outward as the trunk passes its attachment height
        const branchStart = 0.20 + 0.25 * data.tAttach;
        const branchEnd = 0.55 + 0.35 * data.tAttach;
        const branchProgress = Math.max(
          0,
          Math.min(1, (transitionProgress - branchStart) / (branchEnd - branchStart))
        );

        // Cap appears once branch is almost fully extended (progress > 0.80)
        const capProgress = Math.max(0, Math.min(1, (branchProgress - 0.80) / 0.20));

        return (
          <BranchItem
            key={`branch-group-${index}`}
            curve={data.curve}
            capPosition={data.capPosition}
            quaternion={data.capQuaternion}
            branchProgress={branchProgress}
            capProgress={capProgress}
            capGeometry={capGeometry}
            capMaterial={capMaterial}
            color={color}
            stemFade={stemFade}
          />
        );
      })}
    </group>
  );
};

interface BranchItemProps {
  curve: THREE.QuadraticBezierCurve3;
  capPosition: THREE.Vector3;
  quaternion: THREE.Quaternion;
  branchProgress: number;
  capProgress: number;
  capGeometry: THREE.CylinderGeometry;
  capMaterial: THREE.ShaderMaterial;
  color: string;
  stemFade: number;
}

const BranchItem: React.FC<BranchItemProps> = ({
  curve,
  capPosition,
  quaternion,
  branchProgress,
  capProgress,
  capGeometry,
  capMaterial,
  color,
  stemFade,
}) => {
  const branchMaterial = useMemo(() => {
    return new THREE.ShaderMaterial({
      vertexShader: STEM_GROWTH_VERTEX_SHADER,
      fragmentShader: STEM_GROWTH_FRAGMENT_SHADER,
      uniforms: {
        uColor: { value: new THREE.Color(color) },
        uDrawProgress: { value: branchProgress },
        uBaseAlpha: { value: 1.0 },
        uFresnelAlpha: { value: 0.0 },
        uFresnelPower: { value: 2.2 },
        uGlowIntensity: { value: 1.4 },
        uAlphaMultiplier: { value: 1.0 },
      },
      transparent: true,
      depthWrite: true,
      blending: THREE.NormalBlending,
      side: THREE.FrontSide,
    });
  }, []);

  branchMaterial.uniforms.uDrawProgress.value = branchProgress;
  branchMaterial.uniforms.uColor.value.set(color);
  branchMaterial.uniforms.uAlphaMultiplier.value = branchProgress > 0.001 ? stemFade : 0.0;
  branchMaterial.depthWrite = stemFade >= 0.95;

  if (branchProgress <= 0.001 || stemFade <= 0.001) return null;

  return (
    <group>
      {/* Stem Branch Tube */}
      <mesh material={branchMaterial} renderOrder={1}>
        <tubeGeometry args={[curve, 48, 1.5, 16, false]} />
      </mesh>

      {/* Widened Cap at the attachment point */}
      {capProgress > 0.001 && (
        <mesh
          geometry={capGeometry}
          position={capPosition}
          quaternion={quaternion}
          scale={[capProgress * stemFade, capProgress * stemFade, capProgress * stemFade]}
          renderOrder={1}
          material={capMaterial}
        />
      )}
    </group>
  );
};
