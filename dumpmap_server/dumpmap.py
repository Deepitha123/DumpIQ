"""
dumpmap.py — DumpIQ V2 Central Shared State
============================================
Single source of truth for the dump polygon.
Runs on Port 8000 (DumpMap Server).

Cell state constants:
  FREE(0) OCCUPIED(1) RESERVED(2) BOUNDARY(3) PILE(4) HAUL_ROAD(5) EXIT_ROAD(6)
"""

import numpy as np
from collections import deque
from shapely.geometry import Polygon, Point
from typing import Optional, Dict, List, Tuple, Set

FREE       = 0
OCCUPIED   = 1
RESERVED   = 2
BOUNDARY   = 3
PILE       = 4
HAUL_ROAD  = 5
EXIT_ROAD  = 6
LANE       = 7   # Central dump lane — trucks must follow this corridor


class DumpMap:
    def __init__(self, config: dict):
        grid_cfg       = config["grid"]
        self.cell_size = grid_cfg["cell_size"]
        self.cols      = grid_cfg["width_cells"]
        self.rows      = grid_cfg["height_cells"]

        # Core grids
        self.occupancy = np.full((self.rows, self.cols), FREE,  dtype=np.int8)
        self.height    = np.zeros((self.rows, self.cols),       dtype=np.float32)
        self.cell_age  = np.full((self.rows, self.cols), 999,  dtype=np.int32)

        # Reservation layer: (row,col) → {truck_id, region_id, expires}
        self.reservations: Dict[Tuple[int,int], dict] = {}

        # Dump center history for visualization
        self.dump_centers: List[Tuple[int,int]] = []

        # Polygon
        verts = config["dump_polygon"]["vertices"]
        self.polygon = Polygon(verts)

        # Regions
        self.regions = config.get("regions", [])

        # Haul/Exit road cells
        poly_cfg = config["dump_polygon"]
        hr_cfg   = poly_cfg.get("haul_road", {"start": [0, 10], "end": [20, 10]})
        er_cfg   = poly_cfg.get("exit_road", {"start": [90, 8], "end": [118, 8]})

        hr_start = self.world_to_cell(*hr_cfg["start"])
        hr_end   = self.world_to_cell(*hr_cfg["end"])
        er_start = self.world_to_cell(*er_cfg["start"])
        er_end   = self.world_to_cell(*er_cfg["end"])

        self.haul_road_cells: List[Tuple[int,int]] = []
        hr_row = hr_start[0]
        for c in range(min(hr_start[1], hr_end[1]), max(hr_start[1], hr_end[1]) + 1):
            self.haul_road_cells.append((hr_row, c))

        self.exit_road_cells: List[Tuple[int,int]] = []
        er_row = er_start[0]
        for c in range(min(er_start[1], er_end[1]), max(er_start[1], er_end[1]) + 1):
            self.exit_road_cells.append((er_row, c))

        # Dump lane cells (central corridor inside polygon)
        lane_cfg = poly_cfg.get("dump_lane", {})
        self.lane_cells: List[Tuple[int,int]] = []
        self.lane_entry_cell:   Tuple[int,int] = (0, 0)
        self.lane_far_end_cell: Tuple[int,int] = (0, 0)
        if lane_cfg:
            lx0, ly0 = lane_cfg["entry_world"]
            lx1, ly1 = lane_cfg["far_end_world"]
            half_w   = lane_cfg.get("width_cells", 2)
            r0, c0   = self.world_to_cell(lx0, ly0)
            r1, c1   = self.world_to_cell(lx1, ly1)
            self.lane_entry_cell   = (r0, c0)
            self.lane_far_end_cell = (r1, c1)
            # Vertical lane (same col range ± half_w)
            c_min = min(c0, c1) - half_w
            c_max = max(c0, c1) + half_w
            r_min = min(r0, r1)
            r_max = max(r0, r1)
            for r in range(r_min, r_max + 1):
                for c in range(c_min, c_max + 1):
                    if 0 <= r < self.rows and 0 <= c < self.cols:
                        self.lane_cells.append((r, c))

        self._init_boundary()

        # Sim config
        sim = config.get("simulation", {})
        self.dump_radius     = sim.get("dump_radius_cells", 3)
        self.dump_height_inc = sim.get("dump_height_increase", 2.5)
        self.reservation_ttl = sim.get("reservation_expiry_steps", 80)

        self.step = 0

    # ------------------------------------------------------------------ Init
    def _init_boundary(self):
        hr_set   = set(self.haul_road_cells)
        er_set   = set(self.exit_road_cells)
        lane_set = set(self.lane_cells)
        for r in range(self.rows):
            for c in range(self.cols):
                if (r, c) in hr_set:
                    self.occupancy[r, c] = HAUL_ROAD
                elif (r, c) in er_set:
                    self.occupancy[r, c] = EXIT_ROAD
                else:
                    wx, wy = self.cell_to_world(r, c)
                    if not self.polygon.contains(Point(wx, wy)):
                        self.occupancy[r, c] = BOUNDARY

    # ------------------------------------------------------------------ Coords
    def cell_to_world(self, row: int, col: int) -> Tuple[float, float]:
        return (col + 0.5) * self.cell_size, (row + 0.5) * self.cell_size

    def world_to_cell(self, x: float, y: float) -> Tuple[int, int]:
        col = int(x / self.cell_size)
        row = int(y / self.cell_size)
        return (max(0, min(self.rows-1, row)), max(0, min(self.cols-1, col)))

    # ------------------------------------------------------------------ Reservation
    def reserve_region(self, truck_id: str, region_id: str,
                       cells: List[Tuple[int,int]]) -> bool:
        """Atomic check-and-reserve. Must be called under external lock."""
        for cell in cells:
            if cell in self.reservations:
                if self.reservations[cell]["truck_id"] != truck_id:
                    return False
            r, c = cell
            if self.occupancy[r, c] in (OCCUPIED, BOUNDARY, HAUL_ROAD, EXIT_ROAD):
                return False
        for cell in cells:
            self.reservations[cell] = {
                "truck_id": truck_id,
                "region_id": region_id,
                "expires": self.step + self.reservation_ttl
            }
            r, c = cell
            if self.occupancy[r, c] == FREE:
                self.occupancy[r, c] = RESERVED
        return True

    def release_reservation(self, truck_id: str):
        to_remove = [cell for cell, tok in self.reservations.items()
                     if tok["truck_id"] == truck_id]
        for cell in to_remove:
            r, c = cell
            if self.occupancy[r, c] == RESERVED:
                self.occupancy[r, c] = FREE
            del self.reservations[cell]

    def expire_reservations(self):
        expired = [cell for cell, tok in self.reservations.items()
                   if tok["expires"] <= self.step]
        for cell in expired:
            r, c = cell
            if self.occupancy[r, c] == RESERVED:
                self.occupancy[r, c] = FREE
            del self.reservations[cell]

    # ------------------------------------------------------------------ Occupancy
    def set_truck_position(self, truck_id: str,
                           old_cell: Optional[Tuple[int,int]],
                           new_cell: Tuple[int,int]):
        if old_cell:
            r, c = old_cell
            if self.occupancy[r, c] == OCCUPIED:
                self.occupancy[r, c] = FREE
        r, c = new_cell
        self.occupancy[r, c] = OCCUPIED

    def clear_truck_position(self, cell: Tuple[int,int]):
        r, c = cell
        if self.occupancy[r, c] == OCCUPIED:
            self.occupancy[r, c] = FREE

    # ------------------------------------------------------------------ Terrain
    def apply_dump(self, center_cell: Tuple[int,int], payload_tonnes: float):
        cr, cc = center_cell
        radius = self.dump_radius
        scale  = payload_tonnes / 90.0
        for r in range(max(0, cr-radius), min(self.rows, cr+radius+1)):
            for c in range(max(0, cc-radius), min(self.cols, cc+radius+1)):
                if self.occupancy[r, c] in (BOUNDARY, HAUL_ROAD, EXIT_ROAD):
                    continue
                dist = np.sqrt((r-cr)**2 + (c-cc)**2)
                if dist <= radius:
                    falloff = 1.0 - (dist / (radius + 1))
                    self.height[r, c]  += self.dump_height_inc * scale * falloff
                    self.cell_age[r, c] = 0
        self.dump_centers.append(center_cell)
        print(f"  [DumpMap] Dump at {center_cell}, {payload_tonnes}t, step={self.step}")

    def tick_age(self):
        mask = self.cell_age < 999
        self.cell_age[mask] += 1

    # ------------------------------------------------------------------ Connectivity
    def get_free_cells(self) -> Set[Tuple[int,int]]:
        pile_threshold = 0.1
        free = set()
        for r in range(self.rows):
            for c in range(self.cols):
                state = self.occupancy[r, c]
                if state not in (BOUNDARY, HAUL_ROAD, EXIT_ROAD) and self.height[r, c] < pile_threshold:
                    free.add((r, c))
        return free

    def bfs_connected(self, start: Tuple[int,int],
                      free_cells: Optional[Set] = None) -> Set[Tuple[int,int]]:
        if free_cells is None:
            free_cells = self.get_free_cells()
        if start not in free_cells:
            return set()
        visited = {start}
        queue   = deque([start])
        while queue:
            r, c = queue.popleft()
            for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
                nb = (r+dr, c+dc)
                if nb not in visited and nb in free_cells:
                    visited.add(nb)
                    queue.append(nb)
        return visited

    def check_connectivity_after_dump(self, dump_cell: Tuple[int,int],
                                      entry_cell: Tuple[int,int]) -> bool:
        cr, cc  = dump_cell
        radius  = self.dump_radius
        blocked = set()
        for r in range(max(0, cr-radius), min(self.rows, cr+radius+1)):
            for c in range(max(0, cc-radius), min(self.cols, cc+radius+1)):
                dist = np.sqrt((r-cr)**2 + (c-cc)**2)
                if dist <= radius and self.occupancy[r, c] not in (BOUNDARY, HAUL_ROAD, EXIT_ROAD):
                    blocked.add((r, c))
        free_after = self.get_free_cells() - blocked
        if entry_cell not in free_after:
            return False
        reachable = self.bfs_connected(entry_cell, free_after)
        return len(reachable) / max(1, len(free_after)) >= 0.20

    # ------------------------------------------------------------------ Regions
    def get_cells_in_region(self, region_id: str) -> List[Tuple[int,int]]:
        region = next((r for r in self.regions if r["id"] == region_id), None)
        if not region:
            return []
        cx, cy   = region["center"]
        radius_w = region["radius"]
        radius_c = radius_w / self.cell_size
        rc, cc_  = self.world_to_cell(cx, cy)
        cells    = []
        for r in range(max(0, rc-int(radius_c)-1), min(self.rows, rc+int(radius_c)+2)):
            for c in range(max(0, cc_-int(radius_c)-1), min(self.cols, cc_+int(radius_c)+2)):
                if self.occupancy[r, c] in (BOUNDARY, HAUL_ROAD, EXIT_ROAD):
                    continue
                wx, wy = self.cell_to_world(r, c)
                if np.sqrt((wx-cx)**2 + (wy-cy)**2) <= radius_w:
                    cells.append((r, c))
        return cells

    def region_average_height(self, region_id: str) -> float:
        cells = self.get_cells_in_region(region_id)
        if not cells:
            return 0.0
        return float(np.mean([self.height[r, c] for r, c in cells]))

    # ------------------------------------------------------------------ Tick
    def tick(self):
        self.step += 1
        self.expire_reservations()
        self.tick_age()

    # ------------------------------------------------------------------ Serialise
    def to_snapshot(self) -> dict:
        """Full JSON-serialisable snapshot for truck agents and browser."""
        reservations = [
            [r, c, tok["truck_id"], tok["region_id"]]
            for (r, c), tok in self.reservations.items()
        ]
        return {
            "step":              self.step,
            "rows":              self.rows,
            "cols":              self.cols,
            "cell_size":         self.cell_size,
            "height":            self.height.flatten().tolist(),
            "occupancy":         self.occupancy.flatten().tolist(),
            "cell_age":          self.cell_age.flatten().tolist(),
            "reservations":      reservations,
            "dump_centers":      [list(dc) for dc in self.dump_centers],
            "regions":           self.regions,
            "lane_cells":        [list(c) for c in self.lane_cells],
            "lane_entry_cell":   list(self.lane_entry_cell),
            "lane_far_end_cell": list(self.lane_far_end_cell),
        }
