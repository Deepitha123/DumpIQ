import time
import requests

url = "http://localhost:8000/state"
print("Tracing truck positions for 60 seconds...", flush=True)

last_info = {}

for i in range(300):
    try:
        r = requests.get(url, timeout=1)
        data = r.json()
        step = data.get("step")
        trucks = data.get("trucks", [])
        for t in trucks:
            tid = t.get("id")
            cell = t.get("cell")
            prev = t.get("prev_cell")
            state = t.get("state")
            path = t.get("path", [])
            
            key = (state, tuple(cell) if cell else None)
            if last_info.get(tid) != key:
                print(f"[Step {step}] {tid}: {state} {prev} -> {cell} | Path len: {len(path)} | Next: {path[:4]}", flush=True)
                last_info[tid] = key
    except Exception as e:
        print("Error:", e, flush=True)
    time.sleep(0.2)
