"""
server.py — DumpIQ V2 Truck Agent Server (Port 8001)
======================================================
Runs 3 independent truck agent threads.
Each truck pulls state from Port 8000, decides locally, posts back.

Endpoints:
  GET /ping    → health check
  GET /status  → current state of all 3 trucks (debug)
"""

import json
import os
import sys
import time
import threading

import requests
from flask import Flask, jsonify
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from truck_agent import TruckAgent

# ── App setup ─────────────────────────────────────────────────────────────────
app = Flask(__name__)
CORS(app, origins="*")

# ── Load config ───────────────────────────────────────────────────────────────
_cfg_path = os.path.join(os.path.dirname(__file__), "..", "config", "dump_config.json")
with open(_cfg_path) as f:
    CONFIG = json.load(f)

DUMPMAP_URL = "http://localhost:8000"

# ── Truck agents ──────────────────────────────────────────────────────────────
agents: list = []


# ── Wait for DumpMap server ───────────────────────────────────────────────────
def wait_for_dumpmap(max_wait: int = 30):
    print("[8001] Waiting for DumpMap server on port 8000 ...")
    for i in range(max_wait):
        try:
            r = requests.get(f"{DUMPMAP_URL}/ping", timeout=2)
            if r.json().get("ok"):
                print(f"[8001] DumpMap is up (step={r.json().get('step', 0)}). Starting trucks.")
                return True
        except Exception:
            pass
        time.sleep(1)
    print("[8001] ERROR: DumpMap server did not respond in time.")
    return False


def _start_agents():
    """Called in a background thread after server starts."""
    if not wait_for_dumpmap():
        return

    global agents
    for truck_cfg in CONFIG["trucks"]:
        agent = TruckAgent(truck_cfg, CONFIG)
        agents.append(agent)

    print(f"[8001] Starting {len(agents)} truck agent threads ...")
    threads = []
    for agent in agents:
        t = threading.Thread(target=agent.run_loop, daemon=True, name=agent.id)
        t.start()
        threads.append(t)
        print(f"[8001] Thread started for {agent.id}")


# ── REST endpoints ─────────────────────────────────────────────────────────────
@app.route("/ping")
def ping():
    return jsonify({"ok": True, "agents": len(agents)})


@app.route("/status")
def status():
    return jsonify({
        "agents": [a.status() for a in agents]
    })


# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 55)
    print("  DumpIQ V2 — Truck Agent Server")
    print(f"  Trucks: {[t['id'] for t in CONFIG['trucks']]}")
    print(f"  DumpMap URL: {DUMPMAP_URL}")
    print(f"  Listening on http://0.0.0.0:8001")
    print("=" * 55)

    # Start agents in background (after Flask starts)
    init_thread = threading.Thread(target=_start_agents, daemon=True)
    init_thread.start()

    app.run(host="0.0.0.0", port=8001, debug=False, threaded=True)
