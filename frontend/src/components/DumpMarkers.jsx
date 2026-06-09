import React from "react";
import * as THREE from "three";

export function DumpMarkers({ dumpCenters, cellSize, heightGrid, cols }) {
  if (!dumpCenters || dumpCenters.length === 0) return null;

  return (
    <group>
      {dumpCenters.map(([r, c], idx) => {
        const x = (c + 0.5) * cellSize;
        const z = (r + 0.5) * cellSize;
        const cellIdx = r * cols + c;
        const y = (heightGrid && heightGrid[cellIdx] ? heightGrid[cellIdx] : 0.0);

        return (
          <group key={`dump-${r}-${c}-${idx}`} position={[x, y, z]}>
            {/* Tiny red light pole marking the dump spot */}
            <mesh position={[0, 0.75, 0]}>
              <cylinderGeometry args={[0.1, 0.1, 1.5, 6]} />
              <meshStandardMaterial color="#333333" roughness={0.7} />
            </mesh>
            <mesh position={[0, 1.5, 0]}>
              <sphereGeometry args={[0.25, 8, 8]} />
              <meshBasicMaterial color="#ff0055" />
            </mesh>
          </group>
        );
      })}
    </group>
  );
}
