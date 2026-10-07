import React, { useMemo } from 'react';
import * as THREE from 'three';
import { computeClusterCenters } from '../../math/conicalLayout';

export interface GrapeStemProps {
  clusterCount?: number;
}

export const GrapeStem: React.FC<GrapeStemProps> = ({ clusterCount = 10 }) => {
  const { trunkCurve, branchData, trunkStart, trunkEnd } = useMemo(() => {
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

    return { 
      trunkCurve, 
      branchData,
      trunkStart: trunkPoints[0],
      trunkEnd: trunkPoints[trunkPoints.length - 1]
    };
  }, [clusterCount]);

  const stemMaterial = useMemo(() => {
    return new THREE.MeshStandardMaterial({
      color: '#657a44', // natural vine brown-green
      roughness: 0.95,
      metalness: 0.05,
    });
  }, []);

  // Shared geometries
  // Higher poly-count (32 segments) and slightly wider base (3.8) to look perfectly smooth
  const capGeometry = useMemo(() => new THREE.CylinderGeometry(1.5, 3.8, 3.0, 32), []);
  const trunkCapGeometry = useMemo(() => new THREE.SphereGeometry(4.5, 32, 32), []);

  return (
    <group name="GrapeStem">
      {/* Main Trunk */}
      <mesh material={stemMaterial}>
        <tubeGeometry args={[trunkCurve, 128, 4.5, 32, false]} />
      </mesh>
      
      {/* Trunk Rounded Ends */}
      <mesh material={stemMaterial} geometry={trunkCapGeometry} position={trunkStart} />
      <mesh material={stemMaterial} geometry={trunkCapGeometry} position={trunkEnd} />

      
      {/* Branches and Receptacle Caps */}
      {branchData.map((data, index) => (
        <group key={`branch-group-${index}`}>
          {/* Stem Branch */}
          <mesh material={stemMaterial}>
            <tubeGeometry args={[data.curve, 48, 1.5, 16, false]} />
          </mesh>
          {/* Widened Cap at the attachment point */}
          <mesh 
            material={stemMaterial} 
            geometry={capGeometry}
            position={data.capPosition}
            quaternion={data.capQuaternion}
          />
        </group>
      ))}
    </group>
  );
};
