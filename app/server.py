import json
import os
from pathlib import Path
import signal
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

DATA = Path("/data")
SETTINGS = DATA / "storage.json"
NODE = DATA / "node"
LOCK = threading.Lock()
child = None
stopping = threading.Event()


def settings():
    if not SETTINGS.exists():
        return "pruned"
    return json.loads(SETTINGS.read_text())["mode"]


def save_mode(mode):
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps({"mode": mode}) + "\n")
    os.replace(tmp, SETTINGS)


def start_node():
    global child
    NODE.mkdir(parents=True, exist_ok=True)
    mode = settings()
    if mode not in ("pruned", "full"):
        raise ValueError("Invalid storage mode")
    child = subprocess.Popen([
        "bitcoind", f"-datadir={NODE}",
        "-prune=5500" if mode == "pruned" else "-prune=0",
    ])


def stop_node():
    global child
    if child is not None and child.poll() is None:
        child.terminate()
        child.wait()
    child = None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        with LOCK:
            mode = settings()
            status = "Running" if child is not None and child.poll() is None else "Stopped"
        options = "".join(
            f'<option value="{v}"{" selected" if v == mode else ""}>{v}</option>'
            for v in ("pruned", "full")
        )
        body = f"""<!doctype html><html><meta charset="utf-8">
<title>KnotsVault</title><body style="font:16px system-ui;max-width:42rem;margin:3rem auto">
<h1>KnotsVault</h1><p>Node process: {status}</p>
<form method="post" action="/storage"><label>Storage profile
<select name="mode">{options}</select></label> <button>Apply</button></form>
<p>Changing to full storage after pruning requires a fresh data directory and a new sync.
The app never deletes existing node data automatically.</p>
<p>For compressed cold archives, stop the app and use the archive utility described in the README.</p>
</body></html>""".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/storage":
            self.send_error(404)
            return
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 100:
            self.send_error(400)
            return
        mode = parse_qs(self.rfile.read(size).decode()).get("mode", [""])[0]
        if mode not in ("pruned", "full"):
            self.send_error(400)
            return
        with LOCK:
            if mode != settings():
                if mode == "full" and NODE.exists() and any(NODE.iterdir()):
                    self.send_error(409, "Use a fresh data directory for full storage")
                    return
                stop_node()
                save_mode(mode)
                start_node()
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()


def shutdown(*_):
    stopping.set()
    threading.Thread(target=server.shutdown, daemon=True).start()


if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    start_node()
    server = ThreadingHTTPServer(("0.0.0.0", 3000), Handler)
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    try:
        server.serve_forever()
    finally:
        stop_node()
        server.server_close()
