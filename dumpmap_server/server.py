"""
server.py — DumpIQ V2 DumpMap Server (Port 8000)
==================================================
State authority for the entire simulation.

REST API:
  GET  /ping          → health check
  GET  /state         → full snapshot (for truck agents + browser)
  POST /reserve       → atomic reservation (threading.Lock protected)
  POST /release       → free a truck's reservation
  POST /dump          → apply material dump to height map
  POST /truck_pos     → update truck position in registry

SocketIO:
  emit 'state' → full state broadcast to browser at 10Hz
"""

import json
import math
import threading
import time
import os
import sys

from flask import Flask, request, jsonify
from flask_socketio import SocketIO
from flask_cors import CORS

# Add parent dir so we can load config
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dumpmap  import DumpMap, BOUNDARY, FREE, OCCUPIED, RESERVED, HAUL_ROAD, EXIT_ROAD
from safezone import SafeZone, SafetyStatus

# ── App setup ────────────────────────────────────────────────────────────────
app     = Flask(__name__)
CORS(app, origins="*")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# ── Load config ──────────────────────────────────────────────────────────────
_cfg_path = os.path.join(os.path.dirname(__file__), "..", "config", "dump_config.json")
with open(_cfg_path) as f:
    CONFIG = json.load(f)

# ── Core state ───────────────────────────────────────────────────────────────
dumpmap  = DumpMap(CONFIG)
safezone = SafeZone(dumpmap, CONFIG)

# Truck registry: truck_id → {id, cell, state, dumps_completed, region, color, backoff}
truck_registry: dict = {}

# ── Threading lock for atomic reservation ────────────────────────────────────
_state_lock = threading.Lock()

# ── Helpers ───────────────────────────────────────────────────────────────────
def _get_dump_cells(target_cell: tuple) -> list:
    """Return all cells in dump radius + 1 buffer around target."""
    tr, tc = target_cell
    dump_radius = dumpmap.dump_radius + 1
    cells = []
    for r in range(max(0, tr - dump_radius), min(dumpmap.rows, tr + dump_radius + 1)):
        for c in range(max(0, tc - dump_radius), min(dumpmap.cols, tc + dump_radius + 1)):
            if math.sqrt((r - tr)**2 + (c - tc)**2) <= dump_radius:
                if dumpmap.occupancy[r, c] != BOUNDARY:
                    cells.append((r, c))
    return cells


def _build_browser_state() -> dict:
    """Build full state dict for browser + agents."""
    snap = dumpmap.to_snapshot()
    snap["safezone"]       = safezone.to_list()
    snap["trucks"]         = list(truck_registry.values())
    snap["safezone_stats"] = safezone.get_stats()
    snap["polygon_vertices"] = CONFIG["dump_polygon"]["vertices"]
    snap["haul_road"]      = CONFIG["dump_polygon"].get("haul_road")
    snap["exit_road"]      = CONFIG["dump_polygon"].get("exit_road")
    return snap


# ── REST Endpoints ────────────────────────────────────────────────────────────

@app.route("/ping")
def ping():
    return jsonify({"ok": True, "step": dumpmap.step})


@app.route("/state")
def state():
    with _state_lock:
        data = _build_browser_state()
    return jsonify(data)


@app.route("/reserve", methods=["POST"])
def reserve():
    """
    Atomic reservation. Lock ensures only one truck can check-and-commit at a time.
    Body: {truck_id, target_cell: [r, c]}
    """
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "reason": "bad_request"}), 400

    truck_id    = data["truck_id"]
    target_cell = tuple(data["target_cell"])

    with _state_lock:
        cells   = _get_dump_cells(target_cell)
        success = dumpmap.reserve_region(truck_id, "RANDOM", cells)

    if success:
        print(f"  [8000/reserve] OK  - {truck_id} -> {target_cell}")
        return jsonify({"success": True})
    else:
        print(f"  [8000/reserve] FAIL - {truck_id} -> {target_cell} (conflict)")
        return jsonify({"success": False, "reason": "conflict"}), 409


@app.route("/release", methods=["POST"])
def release():
    """Release truck's reservation after dump or abort."""
    data = request.get_json()
    truck_id = data.get("truck_id")
    with _state_lock:
        dumpmap.release_reservation(truck_id)
    print(f"  [8000/release] {truck_id}")
    return jsonify({"ok": True})


@app.route("/dump", methods=["POST"])
def apply_dump():
    """
    Apply material dump to the height map.
    Body: {truck_id, center_cell: [r, c], payload_tonnes}
    """
    data     = request.get_json()
    center   = tuple(data["center_cell"])
    payload  = data["payload_tonnes"]
    truck_id = data["truck_id"]
    with _state_lock:
        dumpmap.apply_dump(center, payload)
        dumpmap.release_reservation(truck_id)
    return jsonify({"ok": True})


@app.route("/truck_pos", methods=["POST"])
def truck_pos():
    """
    Update truck position in the registry. Called by 8001 after every move.
    Body: {id, cell: [r, c], prev_cell: [r, c] | null, state, dumps_completed, region, color, backoff}
    """
    data = request.get_json()
    tid  = data["id"]
    with _state_lock:
        # Update occupancy grid
        prev = data.get("prev_cell")
        curr = tuple(data["cell"])
        if prev:
            dumpmap.set_truck_position(tid, tuple(prev), curr)
        else:
            dumpmap.set_truck_position(tid, None, curr)
        # Update registry
        truck_registry[tid] = data
    return jsonify({"ok": True})


@app.route("/truck_clear", methods=["POST"])
def truck_clear():
    """Clear a truck's occupancy from the grid (e.g. when exiting polygon)."""
    data = request.get_json()
    tid  = data["id"]
    cell = tuple(data["cell"])
    with _state_lock:
        dumpmap.clear_truck_position(cell)
        if tid in truck_registry:
            truck_registry[tid]["state"] = data.get("state", "DONE")
    return jsonify({"ok": True})


# ── Background tick + broadcast ───────────────────────────────────────────────
def _broadcast_loop():
    """Tick DumpMap state and push to browser at 10 Hz."""
    while True:
        with _state_lock:
            dumpmap.tick()
            safezone.tick()
            state = _build_browser_state()
        socketio.emit("state", state)
        time.sleep(0.1)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 55)
    print("  DumpIQ V2 - DumpMap Server")
    print(f"  Grid: {dumpmap.cols}x{dumpmap.rows} cells  "
          f"({dumpmap.cols * dumpmap.cell_size}m x {dumpmap.rows * dumpmap.cell_size}m)")
    print(f"  Regions: {[r['id'] for r in dumpmap.regions]}")
    print(f"  Listening on http://0.0.0.0:8000")
    print("=" * 55)

    t = threading.Thread(target=_broadcast_loop, daemon=True)
    t.start()

    socketio.run(app, host="0.0.0.0", port=8000, debug=False, allow_unsafe_werkzeug=True)
