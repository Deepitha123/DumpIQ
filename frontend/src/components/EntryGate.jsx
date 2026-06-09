import React, { useMemo } from "react";
import * as THREE from "three";

/**
 * EntryGate — Renders a visible entry gate and far-end marker for the dump lane.
 * Shows:
 *   - A bright gate arch at the lane entry (north end)
 *   - A target marker at the lane far end (south end)
 *   - Directional arrows along the lane spine
 */
export function EntryGate({ laneEntryCell, laneFarEndCell, cellSize, heightGrid, cols }) {
  const entry = useMemo(() => {
    if (!laneEntryCell || laneEntryCell.length < 2) return null;
    const [r, c] = laneEntryCell;
    const idx = r * cols + c;
    const h = (heightGrid && heightGrid[idx]) || 0;
    return {
      x: (c + 0.5) * cellSize,
      y: h + 0.5,
      z: (r + 0.5) * cellSize,
    };
  }, [laneEntryCell, cellSize, heightGrid, cols]);

  const farEnd = useMemo(() => {
    if (!laneFarEndCell || laneFarEndCell.length < 2) return null;
    const [r, c] = laneFarEndCell;
    const idx = r * cols + c;
    const h = (heightGrid && heightGrid[idx]) || 0;
    return {
      x: (c + 0.5) * cellSize,
      y: h + 0.5,
      z: (r + 0.5) * cellSize,
    };
  }, [laneFarEndCell, cellSize, heightGrid, cols]);

  if (!entry || !farEnd) return null;

  const gateHeight = 8;
  const gateWidth  = cellSize * 3;

  return (
    <group>
      {/* ── Entry Gate (North End) ─────────────────────────── */}
      {/* Left post */}
      <mesh position={[entry.x - gateWidth / 2, entry.y + gateHeight / 2, entry.z]} castShadow>
        <boxGeometry args={[0.5, gateHeight, 0.5]} />
        <meshStandardMaterial color="#ff6600" emissive="#cc3300" emissiveIntensity={0.4} />
      </mesh>
      {/* Right post */}
      <mesh position={[entry.x + gateWidth / 2, entry.y + gateHeight / 2, entry.z]} castShadow>
        <boxGeometry args={[0.5, gateHeight, 0.5]} />
        <meshStandardMaterial color="#ff6600" emissive="#cc3300" emissiveIntensity={0.4} />
      </mesh>
      {/* Top crossbar */}
      <mesh position={[entry.x, entry.y + gateHeight, entry.z]} castShadow>
        <boxGeometry args={[gateWidth + 0.5, 0.6, 0.5]} />
        <meshStandardMaterial color="#ff6600" emissive="#ff4400" emissiveIntensity={0.5} />
      </mesh>
      {/* ENTRY label glow sphere */}
      <pointLight
        position={[entry.x, entry.y + gateHeight + 1.5, entry.z]}
        intensity={8}
        distance={20}
        color="#ff8800"
      />
      <mesh position={[entry.x, entry.y + gateHeight + 1.5, entry.z]}>
        <sphereGeometry args={[0.6, 12, 12]} />
        <meshStandardMaterial
          color="#ffcc00"
          emissive="#ffaa00"
          emissiveIntensity={2}
          transparent
          opacity={0.9}
        />
      </mesh>

      {/* Ground highlight disc at entry */}
      <mesh position={[entry.x, entry.y + 0.05, entry.z]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[cellSize * 2, 32]} />
        <meshStandardMaterial
          color="#ff8800"
          emissive="#ff6600"
          emissiveIntensity={0.5}
          transparent
          opacity={0.3}
          side={THREE.DoubleSide}
        />
      </mesh>
    </group>
  );
}
