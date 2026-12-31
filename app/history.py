"""Bounded local node metric history, sampled once per minute."""
import json
import os
from pathlib import Path
import threading
import time
PATH = Path("/data/insights-history.json")
LOCK = threading.Lock()
POINTS = []
LIMIT = 1440
def load():
    global POINTS
    try:
        rows = json.loads(PATH.read_text())
        if isinstance(rows, list):
            POINTS = [r for r in rows if isinstance(r, dict)][-LIMIT:]
    except (OSError, ValueError):
        pass
def record(snapshot):
    now = int(time.time())
    chain = snapshot.get("chain") or {}
    pool = snapshot.get("mempool") or {}
    if not chain:
        return
    row = {"time": now, "blocks": chain.get("blocks"),
           "peers": snapshot.get("peers"), "mempool": pool.get("size")}
    with LOCK:
        if POINTS and now - POINTS[-1].get("time", 0) < 60:
            return
        POINTS.append(row)
        del POINTS[:-LIMIT]
        tmp = PATH.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(POINTS, separators=(",", ":")))
            os.replace(tmp, PATH)
        except OSError:
            pass
def read():
    with LOCK:
        return list(POINTS)
