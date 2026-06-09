# DumpIQ V2

**DumpIQ V2** is a real-time mine dump simulation system. It models multiple autonomous haul trucks navigating a configurable dump polygon, competing for dump zones, and building up material height over time — all visualised live in a 3D browser dashboard.

---

## Architecture Overview

```
DumpIQ V2/
├── config/
│   └── dump_config.json        # Grid, truck, region, and simulation parameters
├── dumpmap_server/             # Central state authority  (Port 8000)
│   ├── server.py               # Flask + SocketIO REST API & 10 Hz broadcast
│   ├── dumpmap.py              # Grid occupancy & height-map logic
│   └── safezone.py             # Slope / height safety evaluation
├── truck_agent_server/         # Autonomous truck agents  (Port 8001)
│   ├── server.py               # Flask server + agent thread launcher
│   ├── truck_agent.py          # Per-truck decision loop (navigate → reserve → dump)
│   └── spotiq.py               # Intelligent dump-spot selection
├── frontend/                   # React + Vite 3D visualiser (Port 5173)
│   └── src/
├── requirements.txt            # Python dependencies
└── start.ps1                   # One-command launcher (PowerShell)
```

---

## Services

| Service | Port | Description |
|---|---|---|
| **DumpMap Server** | `8000` | Central state authority. Owns the grid, height map, reservations, and truck registry. Broadcasts full state to the browser at **10 Hz** via SocketIO. |
| **Truck Agent Server** | `8001` | Spawns one thread per truck. Each agent pulls state from port 8000, picks a dump spot, navigates, reserves atomically, dumps, and loops. |
| **React Frontend** | `5173` | Live 3D dashboard. Renders the dump polygon, height map, truck positions, safe/unsafe zones, and simulation stats in real time. |

---

## Simulation Details

- **Grid**: 60 × 50 cells at 2 m/cell (120 m × 100 m total area)
- **Dump polygon**: Irregular 9-vertex polygon with a haul road entry and an exit road
- **Regions**: Three named dump regions — A, B, C — each with a centre and radius
- **Trucks**: T01 (90 t), T02 (120 t), T03 (60 t) — different sizes and turning radii
- **Dump radius**: 3 cells; each dump raises terrain by 2.5 m
- **Safe zone**: Slope capped at 25°, pile height capped at 18 m; violations trigger cooldown

### Truck State Machine
```
ENTERING → NAVIGATING → RESERVING → DUMPING → EXITING → (repeat)
```

### DumpMap REST API (Port 8000)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/ping` | Health check |
| `GET` | `/state` | Full simulation snapshot |
| `POST` | `/reserve` | Atomic cell reservation (mutex-protected) |
| `POST` | `/release` | Release a truck's reservation |
| `POST` | `/dump` | Apply material dump to height map |
| `POST` | `/truck_pos` | Update truck position in registry |
| `POST` | `/truck_clear` | Remove truck occupancy (on exit) |

### Truck Agent API (Port 8001)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/ping` | Health check |
| `GET` | `/status` | Current state of all truck agents |

---

## Prerequisites

### Python
- **Python 3.10+**
- A virtual environment at `./venv/` (used by `start.ps1`)
- Install Python dependencies:
  ```powershell
  pip install -r requirements.txt
  ```

### Node.js
- **Node.js 18+** and **npm**
- Install frontend dependencies (first time only):
  ```powershell
  cd frontend
  npm install
  ```

---

## Quick Start

```powershell
.\start.ps1
```

This single command:
1. Starts the **DumpMap Server** on port 8000
2. Waits 3 seconds, then starts the **Truck Agent Server** on port 8001
3. Starts the **React frontend** via Vite on port 5173 and opens it in your browser

> See [STARTUP.md](STARTUP.md) for detailed manual startup instructions and troubleshooting.

---

## Configuration

All simulation parameters live in [`config/dump_config.json`](config/dump_config.json):

| Section | Key fields |
|---|---|
| `grid` | `cell_size`, `width_cells`, `height_cells` |
| `dump_polygon` | `vertices`, `haul_road`, `exit_road`, `dump_lane` |
| `regions` | `id`, `center`, `radius` |
| `trucks` | `id`, `payload_tonnes`, `width_m`, `length_m`, `speed_cells_per_step` |
| `simulation` | `max_steps`, `dump_radius_cells`, `dump_height_increase`, `step_interval_seconds` |
| `safezone` | `cooldown_steps`, `max_slope_degrees`, `max_pile_height` |

---

## Frontend Stack

| Technology | Role |
|---|---|
| React 19 | UI framework |
| Three.js + React Three Fiber | 3D rendering |
| @react-three/drei | 3D helpers & controls |
| Socket.IO client | Real-time state updates from port 8000 |
| Vite | Dev server & bundler |

---

## Stopping the Simulation

Press **Ctrl+C** in the PowerShell terminal running `start.ps1`. The script will cleanly shut down all three background processes.
