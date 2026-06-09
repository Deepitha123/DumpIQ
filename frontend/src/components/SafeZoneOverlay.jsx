import React from "react";
import * as THREE from "three";

export function SafeZoneOverlay({ safezoneCells, cellSize, heightGrid, cols }) {
  if (!safezoneCells || safezoneCells.length === 0) return null;

  return (
    <group>
      {safezoneCells.map(([r, c, status], idx) => {
        const x = (c + 0.5) * cellSize;
        const z = (r + 0.5) * cellSize;
        const cellIdx = r * cols + c;
        const y = (heightGrid && heightGrid[cellIdx] ? heightGrid[cellIdx] : 0.0) + 0.04; // Slightly lower than reservation overlay, higher than terrain

        // Choose color based on safety status
        let color = "#ffffff";
        let opacity = 0.2;

        if (status === "COOLING") {
          color = "#0088ff"; // Cooling down: Sky Blue
          opacity = 0.25;
        } else if (status === "TOO_STEEP") {
          color = "#ff9900"; // Too steep: Orange
          opacity = 0.25;
        } else if (status === "OVERLOAD") {
          color = "#9900ff"; // Overloaded: Purple
          opacity = 0.3;
        } else if (status === "BOUNDARY") {
          return null; // Don't show boundary overlays, it's already greyed/blocked
        }

        return (
          <mesh key={`sz-${r}-${c}-${idx}`} position={[x, y, z]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[cellSize * 0.9, cellSize * 0.9]} />
            <meshBasicMaterial
              color={color}
              transparent={true}
              opacity={opacity}
              side={THREE.DoubleSide}
              depthWrite={false}
            />
          </mesh>
        );
      })}
    </group>
  );
}
