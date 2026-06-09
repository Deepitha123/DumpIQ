"""
truck_agent.py — DumpIQ V2 Truck Agent
========================================
Self-contained autonomous truck that:
  1. Pulls full snapshot from DumpMap (port 8000) once per cycle
  2. Runs SpotIQ locally on the snapshot (no per-cell network calls)
  3. POSTs reservation / dump / position updates to 8000
  4. Repeats independently in its own thread

States: HAUL_ROAD → STAGING → APPROACHING → DUMPING → EXITING → DONE → (loop)
"""

import time
import math
import threading
import requests
from typing import Optional, Tuple, List

from spotiq import assign_target

DUMPMAP_URL = "http://localhost:8000"

# How long each simulation step takes (seconds)
STEP_INTERVAL = 0.15


class TruckAgent:
    def __init__(self, cfg: dict, config: dict):
        self.id             = cfg["id"]
        self.payload        = cfg["payload_tonnes"]
        self.width_m        = cfg["width_m"]
        self.length_m       = cfg["length_m"]
        self.color          = cfg.get("color", [200, 200, 200])
        self.config         = config

        # Grid params
        cell_size           = config["grid"]["cell_size"]
        hr_cfg              = config["dump_polygon"].get("haul_road", {"start": [0, 10]})
        sx, sy              = hr_cfg["start"]
        spawn_row           = int(sy / cell_size)
        spawn_col           = int(sx / cell_size)

        # Stagger trucks on haul road by their index
        idx                 = int(self.id[-1]) - 1   # T01→0, T02→1, T03→2
        self.spawn_cell: Tuple[int,int] = (spawn_row, spawn_col + idx)

        # Staging cell is end of haul road
        hr_end              = config["dump_polygon"].get("haul_road", {"end": [20, 10]})["end"]
        self.staging_cell: Tuple[int,int] = (int(hr_end[1] / cell_size), int(hr_end[0] / cell_size))

        # Exit cell (end of exit road)
        er_end              = config["dump_polygon"].get("exit_road", {"end": [118, 8]})["end"]
        self.exit_road_end: Tuple[int,int] = (int(er_end[1] / cell_size), int(er_end[0] / cell_size))

        # Exit corridor start (in polygon, where BFS target is)
        ec_start            = config["dump_polygon"]["exit_corridor"]["start"]
        self.exit_target: Tuple[int,int] = (int(ec_start[1] / cell_size), int(ec_start[0] / cell_size))

        # State
        self.state          = "HAUL_ROAD"
        self.cell           = self.spawn_cell
        self.prev_cell      = None
        self.target         = None
        self.approach_path: List[Tuple[int,int]] = []
        self.exit_path:     List[Tuple[int,int]] = []
        self.steps_in_state = 0
        self.dumps_completed= 0
        self.conflict_count = 0
        self.retry_wait     = 0  # steps to wait before retrying

        # Haul road path: move along row to staging
        self.haul_path      = self._build_haul_path()

        self._lock = threading.Lock()
        print(f"[{self.id}] Agent initialised at {self.spawn_cell}")

    # ── Haul road ─────────────────────────────────────────────────────────
    def _build_haul_path(self) -> List[Tuple[int,int]]:
        r = self.spawn_cell[0]
        c_start = self.spawn_cell[1] + 1
        c_end   = self.staging_cell[1] + 1
        return [(r, c) for c in range(c_start, c_end)]

    # ── HTTP helpers ───────────────────────────────────────────────────────
    def _get_snapshot(self) -> Optional[dict]:
        """Pull full map snapshot from 8000. Retry with backoff."""
        for attempt in range(8):
            try:
                r = requests.get(f"{DUMPMAP_URL}/state", timeout=3)
                return r.json()
            except Exception as e:
                wait = 2 ** attempt
                print(f"[{self.id}] Snapshot fail (attempt {attempt+1}): {e}. Retry in {wait}s")
                time.sleep(wait)
        return None

    def _post(self, endpoint: str, data: dict) -> Optional[dict]:
        try:
            r = requests.post(f"{DUMPMAP_URL}/{endpoint}", json=data, timeout=3)
            return r.json()
        except Exception as e:
            print(f"[{self.id}] POST /{endpoint} failed: {e}")
            return None

    def _report_position(self, prev=None):
        """Report current cell to 8000 truck registry."""
        active_path = []
        if self.state == "APPROACHING":
            active_path = list(self.approach_path)
        elif self.state == "EXITING":
            active_path = list(self.exit_path)
        elif self.state == "HAUL_ROAD":
            active_path = list(self.haul_path)

        self._post("truck_pos", {
            "id":              self.id,
            "cell":            list(self.cell),
            "prev_cell":       list(prev) if prev else None,
            "state":           self.state,
            "dumps_completed": self.dumps_completed,
            "region":          None,
            "color":           self.color,
            "backoff":         self.retry_wait,
            "path":            [list(c) for c in active_path],
        })

    # ── Main loop ──────────────────────────────────────────────────────────
    def run_loop(self):
        """Runs forever in its own thread. One step per STEP_INTERVAL."""
        while True:
            try:
                self._step()
            except Exception as e:
                print(f"[{self.id}] Error in step: {e}")
            time.sleep(STEP_INTERVAL)

    def _is_move_safe(self, next_cell: Tuple[int, int], snapshot: dict) -> bool:
        """
        Check if moving to next_cell is safe from colliding/overlapping with other trucks.
        Uses Euclidean distance and allowed separation logic.
        """
        cs = snapshot["cell_size"]
        nr, nc = next_cell
        nx, ny = (nc + 0.5) * cs, (nr + 0.5) * cs

        cr, cc = self.cell
        cx, cy = (cc + 0.5) * cs, (cr + 0.5) * cs

        for t in snapshot.get("trucks", []):
            tid = t.get("id")
            if tid == self.id:
                continue
            
            other_state = t.get("state")
            if other_state == "DONE":
                continue

            ocell = t.get("cell")
            if not ocell:
                continue
            
            orr, oc = ocell
            ox, oy = (oc + 0.5) * cs, (orr + 0.5) * cs

            # Safe distance between this truck and the other truck
            other_cfg = next((tc for tc in self.config["trucks"] if tc["id"] == tid), {})
            other_length = other_cfg.get("length_m", 10.0)
            
            # Safe distance = (length_A + length_B) / 2 + buffer (3.0 meters)
            safe_dist = (self.length_m + other_length) / 2.0 + 3.0

            curr_dist = math.sqrt((cx - ox)**2 + (cy - oy)**2)
            next_dist = math.sqrt((nx - ox)**2 + (ny - oy)**2)

            if next_dist < safe_dist and next_dist < curr_dist:
                # We are too close and getting closer, so block the move
                return False

        return True

    def _step(self):
        self.steps_in_state += 1

        # ── Backoff countdown ──────────────────────────────────────────────
        if self.retry_wait > 0:
            self.retry_wait -= 1
            return

        # ── HAUL_ROAD: move along haul road to staging ────────────────────
        if self.state == "HAUL_ROAD":
            if self.haul_path:
                next_cell = self.haul_path[0]
                snapshot = self._get_snapshot()
                if snapshot and not self._is_move_safe(next_cell, snapshot):
                    print(f"  [{self.id}] Haul road block - waiting for safe distance")
                    return
                prev = self.cell
                self.cell = self.haul_path.pop(0)
                self._report_position(prev)
                print(f"  [{self.id}] Haul road -> {self.cell}")
            else:
                # Arrived at staging
                self.state           = "STAGING"
                self.steps_in_state  = 0
                print(f"  [{self.id}] Arrived at STAGING {self.cell}")
                self._report_position()

        # ── STAGING: request reservation from 8000 ─────────────────────────
        elif self.state == "STAGING":
            snapshot = self._get_snapshot()
            if snapshot is None:
                return

            result = assign_target(
                self.id, self.cell, snapshot, self.config
            )
            if result is None:
                print(f"  [{self.id}] No target available - waiting")
                self.retry_wait = 3
                return

            target_cell  = tuple(result["target_cell"])
            approach_path = [tuple(c) for c in result["approach_path"]]

            # POST reservation to 8000 (atomic lock on 8000 side)
            resp = self._post("reserve", {
                "truck_id":    self.id,
                "target_cell": list(target_cell),
            })
            if resp and resp.get("success"):
                self.target        = target_cell
                self.approach_path = approach_path
                self.state         = "APPROACHING"
                self.steps_in_state = 0
                print(f"  [{self.id}] Reserved {target_cell} - APPROACHING")
                self._report_position()
            else:
                wait = 3 * (self.conflict_count + 1)
                self.conflict_count += 1
                self.retry_wait = wait
                print(f"  [{self.id}] Reservation conflict - backoff {wait} steps")

        # ── APPROACHING: move one step along path ─────────────────────────
        elif self.state == "APPROACHING":
            if not self.approach_path:
                # Arrived at target
                self.state          = "DUMPING"
                self.steps_in_state = 0
                print(f"  [{self.id}] Arrived at {self.cell} - DUMPING")
                self._report_position()
                return

            next_cell = self.approach_path[0]
            snapshot = self._get_snapshot()
            if snapshot and not self._is_move_safe(next_cell, snapshot):
                print(f"  [{self.id}] Approach block - waiting for safe distance to {next_cell}")
                return

            prev       = self.cell
            self.cell  = self.approach_path.pop(0)
            self._report_position(prev)
            print(f"  [{self.id}] Approaching -> {self.cell}")

        # ── DUMPING: wait 3 steps, then apply dump ────────────────────────
        elif self.state == "DUMPING":
            if self.steps_in_state >= 3:
                resp = self._post("dump", {
                    "truck_id":      self.id,
                    "center_cell":   list(self.cell),
                    "payload_tonnes": self.payload,
                })
                if resp and resp.get("ok"):
                    self.dumps_completed += 1
                    print(f"  [{self.id}] Dump complete #{self.dumps_completed} at {self.cell}")

                    # Compute exit path using snapshot
                    snapshot = self._get_snapshot()
                    if snapshot:
                        from spotiq import _bfs_path
                        import numpy as np
                        rows = snapshot["rows"]
                        cols = snapshot["cols"]
                        height    = np.array(snapshot["height"],    dtype=np.float32).reshape(rows, cols)
                        occupancy = np.array(snapshot["occupancy"], dtype=np.int8).reshape(rows, cols)
                        reserved_by_exit = {
                            (e[0], e[1]): e[2]
                            for e in snapshot.get("reservations", [])
                        }
                        path = _bfs_path(self.cell, self.exit_target,
                                         height, occupancy, rows, cols,
                                         reserved_by=reserved_by_exit,
                                         truck_id=self.id,
                                         pile_threshold=2.0)
                        self.exit_path = [tuple(c) for c in (path or [])]
                        # Append exit road cells
                        exit_road = self._exit_road_cells(snapshot)
                        self.exit_path += exit_road

                    self.state          = "EXITING"
                    self.steps_in_state = 0
                    self.conflict_count = 0
                    self._report_position()

        # ── EXITING: move toward exit road ────────────────────────────────
        elif self.state == "EXITING":
            if not self.exit_path:
                # Reached exit — clear occupancy and reset
                self._post("truck_clear", {"id": self.id, "cell": list(self.cell), "state": "DONE"})
                self.state          = "DONE"
                self.steps_in_state = 0
                print(f"  [{self.id}] Exited polygon")
                return

            next_cell = self.exit_path[0]
            snapshot = self._get_snapshot()
            if snapshot and not self._is_move_safe(next_cell, snapshot):
                print(f"  [{self.id}] Exit block - waiting for safe distance to {next_cell}")
                return

            prev      = self.cell
            self.cell = self.exit_path.pop(0)
            self._report_position(prev)
            print(f"  [{self.id}] Exiting -> {self.cell}")

        # ── DONE: reset for next cycle ────────────────────────────────────
        elif self.state == "DONE":
            self._reset()

    def _exit_road_cells(self, snapshot: dict) -> List[Tuple[int,int]]:
        """Build exit road cell list from config."""
        er = self.config["dump_polygon"].get("exit_road", {})
        if not er:
            return []
        cs  = snapshot["cell_size"]
        sx, sy = er["start"]
        ex, ey = er["end"]
        r_road = int(sy / cs)
        c_s    = int(sx / cs)
        c_e    = int(ex / cs)
        step   = 1 if c_e >= c_s else -1
        return [(r_road, c) for c in range(c_s, c_e + step, step)]

    def _reset(self):
        """Reset to HAUL_ROAD for next cycle."""
        self.state          = "HAUL_ROAD"
        self.cell           = self.spawn_cell
        self.prev_cell      = None
        self.target         = None
        self.approach_path  = []
        self.exit_path      = []
        self.steps_in_state = 0
        self.retry_wait     = 0
        self.conflict_count = 0
        self.haul_path      = self._build_haul_path()
        self._report_position()
        print(f"  [{self.id}] Reset -> HAUL_ROAD")

    def status(self) -> dict:
        return {
            "id":              self.id,
            "state":           self.state,
            "cell":            list(self.cell),
            "dumps_completed": self.dumps_completed,
            "retry_wait":      self.retry_wait,
            "conflict_count":  self.conflict_count,
        }
