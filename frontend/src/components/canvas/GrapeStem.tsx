import React, { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { computeClusterCenters } from '../../math/conicalLayout';
import { FRESNEL_VERTEX_SHADER, FRESNEL_FRAGMENT_SHADER } from './ClusterSpheres';

export interface GrapeStemProps {
  clusterCount?: number;
  /** Stem body color (hex). */
  color?: string;
}

export const GrapeStem: React.FC<GrapeStemProps> = ({ clusterCount = 10, color = '#3d4f2e' }) => {
  const { trunkCurve, tailCurve, branchData, trunkStart, trunkEnd } = useMemo(() => {
    const centers = computeClusterCenters(clusterCount);
    
    // Main trunk from top to bottom
    // We curve it deeply down to y=-80 but sweep it into the (-X, -Z) quadrant to elegantly dodge the bottom spheres
    const trunkPoints = [
      new THREE.Vector3(0, 130, 0),
      new THREE.Vector3(6, 80, 5),
      new THREE.Vector3(-8, 30, -4),
      new THREE.Vector3(5, -15, 7),
      new THREE.Vector3(-10, -80, -15) // Deep, sweeping end avoids clusters
    ];
    const trunkCurve = new THREE.CatmullRomCurve3(trunkPoints);

    // Branches
    const branchData = centers.map((center) => {
      const centerVec = new THREE.Vector3(center.x, center.y, center.z);
      
      // Map Y height to a t-parameter on the trunk curve (length in Y is 130 to -80 = 210)
      const t = Math.max(0, Math.min(1, (130 - center.y) / 210));
      const start = trunkCurve.getPoint(t);
      
      // 1. Target is slightly inside the sphere (radius 23.5 instead of 24.0) 
      // This embeds the flat bottom of the cap inside the sphere so the corners don't poke out.
      const dirToStart = new THREE.Vector3().subVectors(start, centerVec).normalize();
      const target = centerVec.clone().add(dirToStart.clone().multiplyScalar(23.5));
      
      // 2. Control point is the midpoint, pulled down to simulate gravity droop
      const dist = start.distanceTo(target);
      const control = new THREE.Vector3().addVectors(start, target).multiplyScalar(0.5);
      control.y -= dist * 0.25; // 25% sag
      
      const curve = new THREE.QuadraticBezierCurve3(start, control, target);

      // 3. Cap (Receptacle) aligns perfectly with the SPHERE'S NORMAL, not the branch.
      // This guarantees the flat bottom of the cylinder is perfectly tangent to the sphere's curvature.
      const capPosition = target.clone().add(dirToStart.clone().multiplyScalar(1.5));
      const capQuaternion = new THREE.Quaternion().setFromUnitVectors(
        new THREE.Vector3(0, 1, 0),
        dirToStart
      );

      return { curve, capPosition, capQuaternion };
    });

    // Tail extension below the trunk end.
    // Built as a separate curve (instead of adding points to the trunk spline) so the
    // branch attachment points above stay exactly where they are. It starts along the
    // trunk's end tangent for a seamless join and keeps sweeping into the (-X, -Z)
    // quadrant, clearing the lowest cluster sphere by ~4.5 units.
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
      trunkEnd: tailCurve.getPoint(1)
    };
  }, [clusterCount]);

  // Same Fresnel edge-glow shader as the cluster spheres, in a muted vine tone.
  // Rendered fully opaque (normal blending + depth write) so nothing shows through
  // the stem, while the shader still brightens the silhouette rim like the spheres.
  const stemMaterial = useMemo(() => {
    return new THREE.ShaderMaterial({
      vertexShader: FRESNEL_VERTEX_SHADER,
      fragmentShader: FRESNEL_FRAGMENT_SHADER,
      uniforms: {
        uColor: { value: new THREE.Color('#3d4f2e') }, // Darker body so the bright rim stands out
        uBaseAlpha: { value: 1.0 },
        uFresnelAlpha: { value: 0.0 },
        uFresnelPower: { value: 2.2 },
        uGlowIntensity: { value: 1.4 },  // Rim brightening, matching the sphere edge glow
        uSelected: { value: 0.0 },
        uHovered: { value: 0.0 },
        uTime: { value: 0.0 },
      },
      transparent: false,
      depthWrite: true,
      blending: THREE.NormalBlending,
      side: THREE.FrontSide,
    });
  }, []);

  // Live-update the body color without rebuilding the material
  useEffect(() => {
    stemMaterial.uniforms.uColor.value.set(color);
  }, [stemMaterial, color]);

  // Shared geometries
  // Higher poly-count (32 segments) and slightly wider base (3.8) to look perfectly smooth
  const capGeometry = useMemo(() => new THREE.CylinderGeometry(1.5, 3.8, 3.0, 32), []);
  const trunkCapGeometry = useMemo(() => new THREE.SphereGeometry(4.5, 32, 32), []);

  return (
    <group name="GrapeStem">
      {/* Main Trunk */}
      <mesh material={stemMaterial} renderOrder={1}>
        <tubeGeometry args={[trunkCurve, 128, 4.5, 32, false]} />
      </mesh>

      {/* Trunk tail extension */}
      <mesh material={stemMaterial} renderOrder={1}>
        <tubeGeometry args={[tailCurve, 64, 4.5, 32, false]} />
      </mesh>
      
      {/* Trunk Rounded Ends */}
      <mesh material={stemMaterial} geometry={trunkCapGeometry} position={trunkStart} renderOrder={1} />
      <mesh material={stemMaterial} geometry={trunkCapGeometry} position={trunkEnd} renderOrder={1} />

      
      {/* Branches and Receptacle Caps */}
      {branchData.map((data, index) => (
        <group key={`branch-group-${index}`}>
          {/* Stem Branch */}
          <mesh material={stemMaterial} renderOrder={1}>
            <tubeGeometry args={[data.curve, 48, 1.5, 16, false]} />
          </mesh>
          {/* Widened Cap at the attachment point */}
          <mesh 
            material={stemMaterial} 
            geometry={capGeometry}
            position={data.capPosition}
            quaternion={data.capQuaternion}
            renderOrder={1}
          />
        </group>
      ))}
    </group>
  );
};
