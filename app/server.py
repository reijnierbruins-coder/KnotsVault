import html
from string import Template
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import archive
import metrics

DATA = Path("/data")
SETTINGS = DATA / "storage.json"
NODE = DATA / "node"
ARCHIVES = DATA / "archives"
LOCK = threading.Lock()
child = None
worker = None
busy = False
message = ""
operation_progress = None
progress_started = 0.0
progress_updated = 0.0


def report_progress(phase, done, total):
    """Publish throttled progress for the active storage operation."""
    global operation_progress, progress_started, progress_updated
    now = time.monotonic()
    with LOCK:
        changed = not operation_progress or operation_progress["phase"] != phase
        if changed:
            progress_started = now
        if not changed and now - progress_updated < 0.5 and (not total or done < total):
            return
        elapsed = now - progress_started
        remaining = max(0, total - done) * elapsed / done if total and done and elapsed >= 2 else None
        operation_progress = {"phase": phase, "done": done, "total": total,
                              "eta_seconds": round(remaining) if remaining is not None else None}
        progress_updated = now


def settings():
    if not SETTINGS.exists():
        return {"mode": "unconfigured", "ever_pruned": False}
    return json.loads(SETTINGS.read_text())


def save(config):
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(config) + "\n")
    os.replace(tmp, SETTINGS)


def start_node():
    global child
    mode = settings()["mode"]
    if mode not in ("pruned", "full"):
        return
    NODE.mkdir(parents=True, exist_ok=True)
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


def change_mode(mode):
    config = settings()
    old = config["mode"]
    if mode == old:
        return
    if mode == "full" and config.get("ever_pruned"):
        raise ValueError("A previously pruned node needs a fresh data directory for full archival.")
    if mode == "full" and old == "unconfigured" and NODE.exists() and any(NODE.iterdir()):
        raise ValueError("Existing unconfigured node data must be moved aside first.")
    if mode == "compressed" and old not in ("pruned", "full"):
        raise ValueError("Start a pruned or full node before creating a compressed archive.")
    if old == "compressed" and mode != config.get("restore_mode", "full"):
        raise ValueError("Restore the archive to its original storage profile first.")
    stop_node()
    try:
        if mode == "compressed":
            ARCHIVES.mkdir(parents=True, exist_ok=True)
            dest = ARCHIVES / f"{old}-{time.time_ns()}.tar.zst"
            total = archive.pack(NODE, dest, progress=report_progress)
            archive.compare(NODE, dest, progress=report_progress)
            save({**config, "mode": "compressed", "archive": dest.name,
                  "restore_mode": old, "archive_bytes": total})
        elif old == "compressed":
            if not NODE.exists():
                archive.restore(ARCHIVES / config["archive"], NODE, progress=report_progress,
                                total=config.get("archive_bytes"))
            save({**config, "mode": mode})
            start_node()
        else:
            save({**config, "mode": mode, "ever_pruned": config.get("ever_pruned", False) or mode == "pruned"})
            start_node()
    except Exception:
        if settings()["mode"] in ("pruned", "full"):
            start_node()
        raise


def remove_uncompressed():
    config = settings()
    if config["mode"] != "compressed" or not NODE.exists():
        raise ValueError("No uncompressed copy is available.")
    stop_node()
    archive.compare(NODE, ARCHIVES / config["archive"], progress=report_progress)
    shutil.rmtree(NODE)


def run_task(action):
    global busy, message, operation_progress
    try:
        action()
        result = "Operation completed."
    except Exception as exc:
        result = f"Operation failed: {exc}"
    with LOCK:
        message = result
        busy = False
        operation_progress = None


def schedule(action):
    global busy, worker, message, operation_progress
    with LOCK:
        if busy:
            return False
        busy = True
        operation_progress = {"phase": "Starting", "done": 0, "total": None, "eta_seconds": None}
        message = "Operation in progress. This may take a long time."
        worker = threading.Thread(target=run_task, args=(action,))
        worker.start()
    return True


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/status":
            with LOCK:
                mode = settings()["mode"]
                running = child is not None and child.poll() is None
                working = busy
                progress = operation_progress
            payload = metrics.snapshot(DATA, NODE, mode, running and not working)
            payload.update(mode=mode, running=running, busy=working, operation_progress=progress)
            self.respond(json.dumps(payload).encode(), "application/json")
            return
        if self.path != "/":
            self.send_error(404)
            return
        with LOCK:
            mode = settings()["mode"]
            working = busy
            notice = html.escape(message)
            status = "Running" if child is not None and child.poll() is None else "Stopped"
        options = "".join(
            f'<option value="{v}"{" selected" if v == mode else ""}>{v.title()}</option>'
            for v in ("pruned", "full", "compressed")
        )
        removal = ""
        if mode == "compressed" and NODE.exists() and not working:
            removal = """<form method="post" action="/remove">
<label><input type="checkbox" name="confirm" value="yes" required>
I understand the uncompressed copy will be removed after comparison with the archive.</label>
<button>Remove uncompressed copy</button></form>"""
        template = Template((Path(__file__).parent / "dashboard.html").read_text())
        body = template.substitute(status=status, mode=mode.title(), notice=notice,
            options=options, disabled="disabled" if working else "", removal=removal,
            working="true" if working else "false").encode()
        self.respond(body, "text/html; charset=utf-8")

    def respond(self, body, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 100:
                raise ValueError()
            form = parse_qs(self.rfile.read(size).decode())
        except (ValueError, UnicodeError):
            self.send_error(400)
            return
        if self.path == "/storage":
            mode = form.get("mode", [""])[0]
            if mode not in ("pruned", "full", "compressed"):
                self.send_error(400)
                return
            action = lambda: change_mode(mode)
        elif self.path == "/remove" and form.get("confirm") == ["yes"]:
            action = remove_uncompressed
        else:
            self.send_error(400)
            return
        if not schedule(action):
            self.send_error(409)
            return
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()


def shutdown(*_):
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
        if worker is not None:
            worker.join()
        stop_node()
        server.server_close()
