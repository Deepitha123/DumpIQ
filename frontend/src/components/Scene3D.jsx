import React from "react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import * as THREE from "three";

import { Terrain } from "./Terrain";
import { Trucks } from "./Trucks";
import { DynamicLanes } from "./DynamicLanes";
import { ReservationZones } from "./ReservationZones";
import { DumpMarkers } from "./DumpMarkers";
import { SafeZoneOverlay } from "./SafeZoneOverlay";
import { PolygonBoundary } from "./PolygonBoundary";
import { EntryGate } from "./EntryGate";

export function Scene3D({ state }) {
  if (!state) {
    return (
      <div className="scene-loading">
        <div className="spinner"></div>
        <p>Awaiting simulation data from DumpMap...</p>
      </div>
    );
  }

  const {
    rows,
    cols,
    cell_size: cellSize,
    height,
    occupancy,
    reservations,
    dump_centers: dumpCenters,
    safezone: safezoneCells,
    polygon_vertices: polygonVertices,
    trucks,
    lane_entry_cell: laneEntryCell,
    lane_far_end_cell: laneFarEndCell,
  } = state;

  // Center of the dump map grid
  const gridCenterX = (cols * cellSize) / 2;
  const gridCenterZ = (rows * cellSize) / 2;

  return (
    <div className="canvas-container">
      <Canvas
        shadows
        camera={{ position: [gridCenterX, 90, gridCenterZ + 100], fov: 45 }}
        onCreated={({ gl }) => {
          gl.setClearColor(new THREE.Color("#14110d"));
        }}
      >
        <ambientLight intensity={0.6} />

        {/* Directional light acting as the sun, casting shadows */}
        <directionalLight
          castShadow
          position={[gridCenterX, 150, gridCenterZ - 100]}
          intensity={1.2}
          shadow-mapSize-width={2048}
          shadow-mapSize-height={2048}
          shadow-camera-far={300}
          shadow-camera-left={-100}
          shadow-camera-right={100}
          shadow-camera-top={100}
          shadow-camera-bottom={-100}
        />

        {/* Helper grid for spatial reference */}
        <gridHelper
          args={[200, 40, "#2a2010", "#1a1408"]}
          position={[gridCenterX, -0.01, gridCenterZ]}
        />

        {/* 3D Simulation Components */}
        <Terrain
          height={height}
          occupancy={occupancy}
          rows={rows}
          cols={cols}
          cellSize={cellSize}
        />

        <PolygonBoundary vertices={polygonVertices} />

        <SafeZoneOverlay
          safezoneCells={safezoneCells}
          cellSize={cellSize}
          heightGrid={height}
          cols={cols}
        />

        <ReservationZones
          reservations={reservations}
          trucks={trucks}
          cellSize={cellSize}
          heightGrid={height}
          cols={cols}
        />

        <DumpMarkers
          dumpCenters={dumpCenters}
          cellSize={cellSize}
          heightGrid={height}
          cols={cols}
        />

        <DynamicLanes
          trucks={trucks}
          cellSize={cellSize}
          heightGrid={height}
          cols={cols}
        />

        <Trucks
          trucks={trucks}
          cellSize={cellSize}
          heightGrid={height}
          cols={cols}
        />

        <EntryGate
          laneEntryCell={laneEntryCell}
          laneFarEndCell={laneFarEndCell}
          cellSize={cellSize}
          heightGrid={height}
          cols={cols}
        />

        {/* Orbit Controls with grid center as target */}
        <OrbitControls
          target={[gridCenterX, 0, gridCenterZ]}
          maxPolarAngle={Math.PI / 2 - 0.05} // prevent going below ground
          minDistance={10}
          maxDistance={300}
        />
      </Canvas>
    </div>
  );
}
