import React, { useMemo, useRef, useEffect } from "react";
import * as THREE from "three";

export function Terrain({ height, occupancy, rows, cols, cellSize }) {
  const geomRef = useRef();

    // Re-generate geometry attributes when height changes
  const { positions, colors, indices } = useMemo(() => {
    if (!height || height.length === 0) {
      return { positions: new Float32Array(0), colors: new Float32Array(0), indices: new Uint32Array(0) };
    }

    const numVertices = rows * cols;
    const pos = new Float32Array(numVertices * 3);
    const cols_arr = new Float32Array(numVertices * 3);

    // ── Color palette ──────────────────────────────────────────
    // Flat/empty dump ground: warm sandy tan
    const sandColor   = new THREE.Color("#c8a96e");
    // Low pile (just started): golden brown
    const lowColor    = new THREE.Color("#b5651d");
    // Mid pile: rich terracotta
    const midColor    = new THREE.Color("#cc4a1a");
    // Peak pile: bright warning red
    const peakColor   = new THREE.Color("#ff1a00");
    // Outside boundary (non-dump): dark charcoal
    const outsideColor = new THREE.Color("#1a1a1a");

    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const idx = r * cols + c;
        const h = height[idx] || 0.0;
        const occ = occupancy ? occupancy[idx] : 0;

        // Position: X = c * cellSize, Y = height, Z = r * cellSize
        pos[idx * 3]     = c * cellSize;
        pos[idx * 3 + 1] = h;
        pos[idx * 3 + 2] = r * cellSize;

        let color;

        if (occ === 3) {
          // BOUNDARY: outside dump polygon — very dark
          color = outsideColor.clone();
        } else if (occ === 5) {
          // HAUL_ROAD: vivid blue-grey so it reads like a road
          color = new THREE.Color("#2e5a8e");
        } else if (occ === 6) {
          // EXIT_ROAD: teal-grey
          color = new THREE.Color("#1e6e5a");
        } else {
          // Normal dump polygon cell — color by pile height
          if (h <= 0.1) {
            // Empty: bright sandy tan floor
            color = sandColor.clone();
          } else {
            const ratio = Math.min(h / 18.0, 1.0);
            if (ratio < 0.33) {
              // Low pile: sand → golden brown
              color = sandColor.clone().lerp(lowColor, ratio / 0.33);
            } else if (ratio < 0.66) {
              // Mid pile: golden brown → terracotta
              color = lowColor.clone().lerp(midColor, (ratio - 0.33) / 0.33);
            } else {
              // High pile: terracotta → warning red
              color = midColor.clone().lerp(peakColor, (ratio - 0.66) / 0.34);
            }
          }
        }

        cols_arr[idx * 3]     = color.r;
        cols_arr[idx * 3 + 1] = color.g;
        cols_arr[idx * 3 + 2] = color.b;

      }
    }

    // Indices for grid quads (2 triangles per quad)
    const ind = [];
    for (let r = 0; r < rows - 1; r++) {
      for (let c = 0; c < cols - 1; c++) {
        const i0 = r * cols + c;
        const i1 = r * cols + (c + 1);
        const i2 = (r + 1) * cols + c;
        const i3 = (r + 1) * cols + (c + 1);

        // First triangle
        ind.push(i0, i2, i1);
        // Second triangle
        ind.push(i1, i2, i3);
      }
    }

    return {
      positions: pos,
      colors: cols_arr,
      indices: new Uint32Array(ind),
    };
  }, [height, occupancy, rows, cols, cellSize]);

  // Update geometry attributes on change
  useEffect(() => {
    if (geomRef.current && positions.length > 0) {
      geomRef.current.setAttribute("position", new THREE.BufferAttribute(positions, 3));
      geomRef.current.setAttribute("color", new THREE.BufferAttribute(colors, 3));
      geomRef.current.setIndex(new THREE.BufferAttribute(indices, 1));
      geomRef.current.computeVertexNormals();
      geomRef.current.attributes.position.needsUpdate = true;
      geomRef.current.attributes.color.needsUpdate = true;
    }
  }, [positions, colors, indices]);

  if (!height || height.length === 0) return null;

  return (
    <group>
      {/* Solid Terrain Mesh */}
      <mesh castShadow receiveShadow>
        <bufferGeometry ref={geomRef} />
        <meshStandardMaterial
          vertexColors
          roughness={0.8}
          metalness={0.1}
          flatShading={true}
          side={THREE.DoubleSide}
        />
      </mesh>

      {/* Subtle Wireframe Overlay for Grid lines */}
      <mesh position={[0, 0.005, 0]}>
        <bufferGeometry>
          <bufferAttribute
            attach="attributes-position"
            array={positions}
            count={positions.length / 3}
            itemSize={3}
          />
          <bufferAttribute
            attach="index"
            array={indices}
            count={indices.length}
            itemSize={1}
          />
        </bufferGeometry>
        <meshBasicMaterial
          color="#3a3530"
          wireframe={true}
          transparent={true}
          opacity={0.15}
          side={THREE.DoubleSide}
        />
      </mesh>
    </group>
  );
}
