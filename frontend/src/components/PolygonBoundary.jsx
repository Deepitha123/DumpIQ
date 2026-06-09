import React from "react";
import { Line } from "@react-three/drei";

export function PolygonBoundary({ vertices }) {
  if (!vertices || vertices.length === 0) return null;

  // Map vertices [x, y] to [x, 0.05, y] in Three.js (Y is up, Z is depth)
  const points = vertices.map(([x, y]) => [x, 0.05, y]);
  // Close the loop
  points.push([vertices[0][0], 0.05, vertices[0][1]]);

  return (
    <Line
      points={points}
      color="#00ffcc"
      lineWidth={3}
      dashed={false}
    />
  );
}
