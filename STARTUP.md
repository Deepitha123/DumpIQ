# DumpIQ V2 — Startup Guide

## One-Command Start (Recommended)

Open **PowerShell** in the project root and run:

```powershell
.\start.ps1
```

This will start all three services automatically and open the dashboard in your browser.

> ⚠️ Do **not** run this with `python start.ps1` — it is a PowerShell script, not a Python file.

---

## Prerequisites Checklist

Before running for the first time, make sure the following are set up:

### 1. Python Virtual Environment

The script expects a virtual environment at:
```
venv/
```

To create it (if it does not exist):
```powershell
python -m venv venv
```

Then activate and install dependencies:
```powershell
.\venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Node.js / npm (Frontend)

Install frontend dependencies once:
```powershell
cd frontend
npm install
cd ..
```

---

## Manual Startup (3 Separate Terminals)

If you prefer to run each service independently (useful for debugging):

### Terminal 1 — DumpMap Server (Port 8000)
```powershell
.\venv\Scripts\python.exe dumpmap_server/server.py
```

Wait for output:
```
  DumpIQ V2 - DumpMap Server
  Listening on http://0.0.0.0:8000
```

### Terminal 2 — Truck Agent Server (Port 8001)
```powershell
.\venv\Scripts\python.exe truck_agent_server/server.py
```

Wait for:
```
  DumpMap is up. Starting trucks.
  Thread started for T01
  Thread started for T02
  Thread started for T03
```

### Terminal 3 — React Frontend (Port 5173)
```powershell
cd frontend
npm run dev -- --open
```

Then open your browser to: **http://localhost:5173**

---

## Service URLs

| Service | URL | Purpose |
|---|---|---|
| React Dashboard | http://localhost:5173 | Live 3D visualiser |
| DumpMap API | http://localhost:8000 | Central simulation state |
| DumpMap Health | http://localhost:8000/ping | Check if server is up |
| DumpMap State | http://localhost:8000/state | Full simulation snapshot (JSON) |
| Truck Agent API | http://localhost:8001 | Agent status |
| Truck Health | http://localhost:8001/ping | Check if trucks are running |
| Truck Status | http://localhost:8001/status | Per-truck debug info |

---

## Startup Order

The services **must start in this order**:

```
1. DumpMap Server  (port 8000)   ← must be up first
        ↓  (3 second wait)
2. Truck Agent Server (port 8001) ← waits for 8000 to respond /ping
        ↓
3. React Frontend (port 5173)    ← can start at any time
```

The Truck Agent Server will automatically poll port 8000 for up to **30 seconds** before giving up.

---

## Troubleshooting

### ❌ `start.ps1 is not recognized`
Run with the `.\` prefix:
```powershell
.\start.ps1
```

### ❌ `SyntaxError: invalid syntax` when running start.ps1
You ran it with Python. Use PowerShell, not Python:
```powershell
# Wrong
python start.ps1

# Correct
.\start.ps1
```

### ❌ PowerShell execution policy error
```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

### ❌ Truck Agent Server exits immediately
- DumpMap Server (port 8000) didn't start in time.
- Start the DumpMap Server first and wait for it to print "Listening on http://0.0.0.0:8000" before starting the truck server.

### ❌ Frontend shows blank / no data
- Check that the DumpMap Server is running on port 8000.
- Open http://localhost:8000/ping in your browser — it should return `{"ok": true}`.
- Check for CORS errors in the browser console.

### ❌ `npm run dev` fails
- Make sure you've run `npm install` inside the `frontend/` directory.
- Requires Node.js 18 or newer.

### ❌ Port already in use
Kill whichever process is using the port:
```powershell
# Find process on port 8000
netstat -ano | findstr :8000

# Kill by PID (replace 12345 with actual PID)
taskkill /PID 12345 /F
```

---

## Stopping the Simulation

- **Via start.ps1**: Press **Ctrl+C** in the PowerShell window. All three processes will be stopped automatically.
- **Manual**: Close each terminal window, or use `Ctrl+C` in each one individually.
