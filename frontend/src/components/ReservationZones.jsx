import React from "react";
import * as THREE from "three";

export function ReservationZones({ reservations, trucks, cellSize, heightGrid, cols }) {
  if (!reservations || reservations.length === 0) return null;

  // Build a map of truck_id to color string for convenience
  const truckColorMap = {};
  if (trucks) {
    trucks.forEach((t) => {
      truckColorMap[t.id] = `rgb(${t.color[0]}, ${t.color[1]}, ${t.color[2]})`;
    });
  }

  return (
    <group>
      {reservations.map(([r, c, truckId, regionId], idx) => {
        const x = (c + 0.5) * cellSize;
        const z = (r + 0.5) * cellSize;
        const cellIdx = r * cols + c;
        const y = (heightGrid && heightGrid[cellIdx] ? heightGrid[cellIdx] : 0.0) + 0.08; // offset to prevent z-fighting

        const color = truckColorMap[truckId] || "#00f3ff";

        return (
          <mesh key={`${r}-${c}-${idx}`} position={[x, y, z]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[cellSize * 0.9, cellSize * 0.9]} />
            <meshBasicMaterial
              color={color}
              transparent={true}
              opacity={0.35}
              side={THREE.DoubleSide}
              depthWrite={false}
            />
          </mesh>
        );
      })}
    </group>
  );
}
