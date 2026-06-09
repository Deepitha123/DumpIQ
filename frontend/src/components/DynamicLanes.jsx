import React from "react";
import { Line } from "@react-three/drei";
import * as THREE from "three";

export function DynamicLanes({ trucks, cellSize, heightGrid, cols }) {
  if (!trucks || trucks.length === 0) return null;

  return (
    <group>
      {trucks.map((truck) => {
        // Only render paths for active trucks that are approaching or exiting
        if (
          truck.state === "DONE" ||
          !truck.path ||
          truck.path.length === 0
        ) {
          return null;
        }

        // Build array of [x, y, z] points for the line
        const points = [];

        // If there is a previous cell, start from there to cover the segment currently being traversed
        if (truck.prev_cell && truck.prev_cell.length === 2) {
          const [prevR, prevC] = truck.prev_cell;
          const prevX = (prevC + 0.5) * cellSize;
          const prevZ = (prevR + 0.5) * cellSize;
          const prevIdx = prevR * cols + prevC;
          const prevY = (heightGrid && heightGrid[prevIdx]) ? heightGrid[prevIdx] : 0.0;
          points.push([prevX, prevY + 0.15, prevZ]);
        }

        // Add the truck's current target cell
        const [currR, currC] = truck.cell;
        const startX = (currC + 0.5) * cellSize;
        const startZ = (currR + 0.5) * cellSize;
        const startIdx = currR * cols + currC;
        const startY = (heightGrid && heightGrid[startIdx]) ? heightGrid[startIdx] : 0.0;
        points.push([startX, startY + 0.15, startZ]);

        // Add each step in the path
        truck.path.forEach(([r, c]) => {
          const x = (c + 0.5) * cellSize;
          const z = (r + 0.5) * cellSize;
          const idx = r * cols + c;
          const y = (heightGrid && heightGrid[idx]) ? heightGrid[idx] : 0.0;
          points.push([x, y + 0.15, z]);
        });

        if (points.length < 2) return null;

        // Custom color based on truck's rgb array
        const color = `rgb(${truck.color[0]}, ${truck.color[1]}, ${truck.color[2]})`;

        return (
          <Line
            key={truck.id}
            points={points}
            color={color}
            lineWidth={6}          // Nice, premium visible width
            opacity={0.65}         // Glowing semi-transparent look
            transparent={true}
          />
        );
      })}
    </group>
  );
}
