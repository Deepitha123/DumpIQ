"""
spotiq.py — DumpIQ V2 SpotIQ (Lane-Constrained)
================================================
Trucks MUST:
  1. Enter from the entry point and travel ONLY along the dump lane
  2. Reach the far end of the lane first
  3. Dump from the far end, filling outward from there back toward entry

No random scatter. Systematic far-end-first progressive filling.
"""

import numpy as np
import random
import math
from collections import deque
from typing import Optional, Tuple, List, Dict

BOUNDARY  = 3
HAUL_ROAD = 5
EXIT_ROAD = 6
OCCUPIED  = 1
LANE      = 7


def assign_target(truck_id: str,
                  truck_cell: Tuple[int, int],
                  snapshot: dict,
                  config: dict) -> Optional[dict]:
    """
    Lane-constrained dump target assignment.

    Strategy:
      Phase 1 — Drive truck down the lane to the far end cell
      Phase 2 — Pick the farthest-from-entry FREE cell adjacent to or near the lane,
                 BFS path goes: truck → (via lane) → far_end → target
    """
    rows      = snapshot["rows"]
    cols      = snapshot["cols"]
    cell_size = snapshot["cell_size"]

    height    = np.array(snapshot["height"],    dtype=np.float32).reshape(rows, cols)
    occupancy = np.array(snapshot["occupancy"], dtype=np.int8).reshape(rows, cols)
    cell_age  = np.array(snapshot["cell_age"],  dtype=np.int32).reshape(rows, cols)

    # Lane geometry from snapshot
    lane_cells_raw   = snapshot.get("lane_cells", [])
    lane_cells       = set(tuple(c) for c in lane_cells_raw)
    raw_entry  = tuple(snapshot.get("lane_entry_cell",   [0, 0]))
    raw_far    = tuple(snapshot.get("lane_far_end_cell", [0, 0]))

    # Dynamically construct separate parallel lanes for each truck
    # T01 -> offset -4 (col 26), T02 -> offset 0 (col 30), T03 -> offset +4 (col 34)
    idx = int(truck_id[-1]) - 1 if truck_id[-1].isdigit() else 1
    col_offset = (idx - 1) * 4
    
    c_entry = max(0, min(cols - 1, raw_entry[1] + col_offset))
    c_far   = max(0, min(cols - 1, raw_far[1] + col_offset))
    lane_entry_cell   = (raw_entry[0], c_entry)
    lane_far_end_cell = (raw_far[0],   c_far)

    # Build truck-position set (for collision avoidance)
    other_truck_cells = set()
    for t in snapshot.get("trucks", []):
        tid  = t.get("id") if isinstance(t, dict) else None
        cell = t.get("cell") if isinstance(t, dict) else None
        if tid and tid != truck_id and cell and len(cell) == 2:
            other_truck_cells.add(tuple(cell))

    # Build reservation lookup
    reserved_by = {}
    for entry in snapshot.get("reservations", []):
        r, c, tid, rid = entry
        reserved_by[(r, c)] = tid

    # Config thresholds
    sim_cfg     = config.get("simulation", {})
    sz_cfg      = config.get("safezone",   {})
    dump_radius = sim_cfg.get("dump_radius_cells",  3)
    cooldown    = sz_cfg.get("cooldown_steps",      20)
    max_height  = sz_cfg.get("max_pile_height",     18.0)
    max_slope   = sz_cfg.get("max_slope_degrees",   25.0)

    # Entry cell from polygon vertices
    verts = config["dump_polygon"]["vertices"]
    ex, ey = verts[0]
    entry_cell = (int(ey / cell_size), int(ex / cell_size))

    # ── Phase 1: If truck is not yet at the far end, send it down the lane ──
    # Build the ordered lane path from lane_entry_cell to lane_far_end_cell
    ordered_lane = _lane_spine(lane_entry_cell, lane_far_end_cell)

    # ── Phase 2: Find farthest free dump candidate from entry ────────────────
    # Search cells in order: far end of lane outward, then progressively closer
    candidates = []
    for r in range(rows):
        for c in range(cols):
            occ = occupancy[r, c]
            if occ in (BOUNDARY, HAUL_ROAD, EXIT_ROAD):
                continue
            if height[r, c] >= 0.1:
                continue
            candidates.append((r, c))

    # Sort: farthest from entry first (far-end priority)
    er, ec = entry_cell
    candidates.sort(key=lambda p: -math.sqrt((p[0]-er)**2 + (p[1]-ec)**2))

    # Spread within each band
    band = max(1, len(candidates) // 8)
    for i in range(0, len(candidates), band):
        chunk = candidates[i:i+band]
        random.shuffle(chunk)
        candidates[i:i+band] = chunk

    # ── Phase 3: For each candidate, build a lane-constrained path ───────────
    for cell in candidates:
        tr, tc = cell

        # Conflict check
        if _has_conflict(tr, tc, dump_radius, rows, cols, occupancy, reserved_by, truck_id):
            continue

        # Safety check
        if not _is_safe_local(tr, tc, height, occupancy, cell_age, rows, cols,
                               cooldown, max_height, max_slope, cell_size):
            continue

        # Connectivity check
        if not _check_connectivity(cell, entry_cell, height, occupancy,
                                   dump_radius, rows, cols):
            continue

        # Build lane-constrained path
        path = _lane_constrained_path(
            start             = truck_cell,
            target            = cell,
            lane_entry        = lane_entry_cell,
            lane_far_end      = lane_far_end_cell,
            ordered_lane      = ordered_lane,
            lane_cells        = lane_cells,
            height            = height,
            occupancy         = occupancy,
            rows              = rows,
            cols              = cols,
            reserved_by       = reserved_by,
            truck_id          = truck_id,
            other_trucks      = other_truck_cells
        )
        if path is not None:
            return {
                "target_cell":   cell,
                "approach_path": path,
            }

    return None


# ── Lane helpers ─────────────────────────────────────────────────────────────

def _lane_spine(entry: Tuple[int,int], far_end: Tuple[int,int]) -> List[Tuple[int,int]]:
    """Bresenham line from lane entry to lane far end — the spine trucks follow."""
    r0, c0 = entry
    r1, c1 = far_end
    cells = []
    dr = abs(r1 - r0); sr = 1 if r1 > r0 else -1
    dc = abs(c1 - c0); sc = 1 if c1 > c0 else -1
    err = dr - dc
    r, c = r0, c0
    while True:
        cells.append((r, c))
        if r == r1 and c == c1:
            break
        e2 = 2 * err
        if e2 > -dc:
            err -= dc; r += sr
        if e2 < dr:
            err += dr; c += sc
    return cells


def _lane_constrained_path(
    start, target, lane_entry, lane_far_end,
    ordered_lane, lane_cells, height, occupancy,
    rows, cols, reserved_by, truck_id, other_trucks
) -> Optional[List[Tuple[int, int]]]:
    """
    Build a 3-segment path:
      1. BFS: start → lane_entry  (open BFS, avoid occupied/other trucks)
      2. Lane walk: lane_entry → lane_far_end  (follow lane spine)
      3. BFS: lane_far_end → target  (short hop off lane to dump spot)
    """
    # Segment 1 & 2: path from start to lane_far_end
    if start in ordered_lane:
        seg1 = []
        idx = ordered_lane.index(start)
        seg2 = ordered_lane[idx:]
    else:
        seg1 = _bfs_path(start, lane_entry, height, occupancy, rows, cols,
                         reserved_by, truck_id, other_trucks, pile_threshold=0.1)
        if seg1 is None:
            # fallback: try to route to any cell on the lane spine
            for lc in ordered_lane:
                seg1 = _bfs_path(start, lc, height, occupancy, rows, cols,
                                 reserved_by, truck_id, other_trucks, pile_threshold=0.1)
                if seg1 is not None:
                    idx = ordered_lane.index(lc)
                    seg2 = ordered_lane[idx:]
                    break
            if seg1 is None:
                return None
        else:
            seg2 = list(ordered_lane)

    # Segment 3: lane_far_end → target (short BFS, can cross lane cells)
    if target == lane_far_end:
        seg3 = []
    else:
        seg3 = _bfs_path(lane_far_end, target, height, occupancy, rows, cols,
                         reserved_by, truck_id, other_trucks, pile_threshold=0.1,
                         allow_lane=True)
        if seg3 is None:
            # fallback: try from anywhere on the lane spine
            for lc in reversed(ordered_lane):
                seg3 = _bfs_path(lc, target, height, occupancy, rows, cols,
                                 reserved_by, truck_id, other_trucks,
                                 pile_threshold=0.1, allow_lane=True)
                if seg3 is not None:
                    # rebuild seg2 to only go to lc
                    if lc in seg2:
                        idx = seg2.index(lc)
                        seg2 = seg2[:idx+1]
                    break
            if seg3 is None:
                return None

    # Stitch: remove duplicates at junctions
    full_path = seg1 + seg2 + seg3
    # Deduplicate consecutive identical cells
    deduped = []
    for cell in full_path:
        if not deduped or deduped[-1] != cell:
            deduped.append(cell)
    # Remove the start cell (truck is already there)
    if deduped and deduped[0] == start:
        deduped = deduped[1:]
    return deduped


# ── Internal helpers ──────────────────────────────────────────────────────────

def _has_conflict(tr, tc, dump_radius, rows, cols, occupancy, reserved_by, truck_id):
    buf = dump_radius + 1
    for r in range(max(0, tr-buf), min(rows, tr+buf+1)):
        for c in range(max(0, tc-buf), min(cols, tc+buf+1)):
            if math.sqrt((r-tr)**2 + (c-tc)**2) <= buf:
                owner = reserved_by.get((r, c))
                if owner and owner != truck_id:
                    return True
                if occupancy[r, c] == OCCUPIED:
                    return True
    return False


def _is_safe_local(r, c, height, occupancy, cell_age, rows, cols,
                   cooldown, max_height, max_slope, cell_size):
    if cell_age[r, c] < cooldown:
        return False
    if height[r, c] >= max_height:
        return False
    h0 = height[r, c]
    max_diff = 0.0
    for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
        nr, nc = r+dr, c+dc
        if 0 <= nr < rows and 0 <= nc < cols:
            if occupancy[nr, nc] not in (BOUNDARY, HAUL_ROAD, EXIT_ROAD):
                max_diff = max(max_diff, abs(height[nr, nc] - h0))
    slope = math.degrees(math.atan2(max_diff, cell_size))
    return slope <= max_slope


def _check_connectivity(dump_cell, entry_cell, height, occupancy, dump_radius, rows, cols):
    tr, tc = dump_cell
    blocked = set()
    for r in range(max(0, tr-dump_radius), min(rows, tr+dump_radius+1)):
        for c in range(max(0, tc-dump_radius), min(cols, tc+dump_radius+1)):
            if math.sqrt((r-tr)**2 + (c-tc)**2) <= dump_radius:
                if occupancy[r, c] not in (BOUNDARY, HAUL_ROAD, EXIT_ROAD):
                    blocked.add((r, c))
    free_after = set()
    for r in range(rows):
        for c in range(cols):
            s = occupancy[r, c]
            if s not in (BOUNDARY, HAUL_ROAD, EXIT_ROAD) and height[r, c] < 0.1:
                if (r, c) not in blocked:
                    free_after.add((r, c))
    if entry_cell not in free_after:
        return False
    visited = {entry_cell}
    q = deque([entry_cell])
    while q:
        r, c = q.popleft()
        for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
            nb = (r+dr, c+dc)
            if nb not in visited and nb in free_after:
                visited.add(nb)
                q.append(nb)
    return len(visited) / max(1, len(free_after)) >= 0.20


def _bfs_path(start, end, height, occupancy, rows, cols,
              reserved_by, truck_id="", other_trucks=None,
              pile_threshold=0.1, allow_lane=False):
    """
    BFS from start → end.
    allow_lane=True means LANE cells are treated as passable (for seg3).
    """
    if other_trucks is None:
        other_trucks = set()
    if start == end:
        return []

    def passable(r, c, strict):
        if not (0 <= r < rows and 0 <= c < cols):
            return False
        occ = occupancy[r, c]
        if occ == BOUNDARY:
            return False
        if occ == OCCUPIED:
            return False
        if (r, c) in other_trucks:
            return False
        owner = reserved_by.get((r, c))
        if owner and owner != truck_id:
            return False
        # Lane cells are passable in seg3 (allow_lane) but blocked in seg1
        if not allow_lane and occ == LANE:
            pass  # actually lane cells ARE passable in seg1 too — trucks enter lane
        if strict and height[r, c] >= pile_threshold:
            return False
        return True

    def bfs(strict):
        q       = deque([(start, [start])])
        visited = {start}
        while q:
            (r, c), path = q.popleft()
            for dr, dc in [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)]:
                nb = (r+dr, c+dc)
                if nb == end:
                    return path[1:] + [end]
                if nb not in visited and passable(nb[0], nb[1], strict):
                    visited.add(nb)
                    q.append((nb, path + [nb]))
        return None

    return bfs(strict=True) or bfs(strict=False)
