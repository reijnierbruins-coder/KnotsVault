import html
from string import Template
import json
import os
import rpc_access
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
import history
import rolling
import node_settings as node_config

DATA = Path("/data")
SETTINGS = DATA / "storage.json"
NODE_SETTINGS = DATA / "node-settings.json"
NODE = DATA / "node"
ARCHIVES = DATA / "archives"
LOCK = threading.Lock()
child = None
rolling_worker = None
worker = None
busy = False
message = ""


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
    global child, rolling_worker
    config = settings()
    mode = config["mode"]
    if mode not in ("pruned", "full", "rolling", "rolling-pruned"):
        return
    NODE.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.pop("KNOTSVAULT_ROLLING", None)
    env.pop("KNOTSVAULT_ROLLING_PRUNED", None)
    if mode in ("rolling", "rolling-pruned"):
        env["KNOTSVAULT_ROLLING"] = "1"
    if mode == "rolling-pruned":
        env["KNOTSVAULT_ROLLING_PRUNED"] = "1"
    prune = mode in ("pruned", "rolling-pruned") or (mode == "rolling" and config.get("ever_pruned"))
    rpc = rpc_access.ensure(DATA)
    node_opts = node_config.for_mode(mode)
    child = subprocess.Popen([
        "bitcoind", f"-datadir={NODE}",
        "-prune=5500" if prune else "-prune=0",
        "-server=1", "-rpcport=18443", "-rpcbind=0.0.0.0:18443",
        "-rpcallowip=10.0.0.0/8", "-rpcallowip=172.16.0.0/12",
        "-rpcallowip=192.168.0.0/16", "-rpcallowip=127.0.0.1",
        f"-rpcauth={rpc['rpcauth']}",
        *node_config.arguments(node_opts),
    ], env=env)
    if mode in ("rolling", "rolling-pruned"):
        def tip():
            result = rpc_access.cli(DATA, NODE, "getblockcount", timeout=15)
            return int(result.stdout.strip())
        rolling_worker = rolling.Worker(NODE / "blocks", tip)
        rolling_worker.start()


def stop_node():
    global child, rolling_worker
    if rolling_worker is not None:
        rolling_worker.stop()
        rolling_worker = None
    if child is not None and child.poll() is None:
        child.terminate()
        child.wait()
    child = None


def change_mode(mode):
    config = settings()
    old = config["mode"]
    if mode == old:
        return
    if mode in ("full", "rolling") and config.get("ever_pruned"):
        raise ValueError("A previously pruned node needs a fresh data directory for full archival.")
    if mode == "full" and old == "unconfigured" and NODE.exists() and any(NODE.iterdir()):
        raise ValueError("Existing unconfigured node data must be moved aside first.")
    if mode == "compressed" and old not in ("pruned", "full"):
        raise ValueError("Start a pruned or full node before creating a compressed archive.")
    if mode in ("pruned", "rolling", "rolling-pruned") and node_config.load()["blockfilterindex"]:
        raise ValueError("Disable the block filter index before switching to a pruned or online-compressed profile.")
    if old == "compressed" and mode != config.get("restore_mode", "full"):
        raise ValueError("Restore the archive to its original storage profile first.")
    
    stop_node()
    try:
        if old in ("rolling", "rolling-pruned"):
            rolling.restore_all(NODE / "blocks")
            save({**config, "mode": mode, "ever_pruned": config.get("ever_pruned", False) or mode in ("pruned", "rolling-pruned")})
            start_node()
        elif mode == "compressed":
            ARCHIVES.mkdir(parents=True, exist_ok=True)
            dest = ARCHIVES / f"{old}-{time.time_ns()}.tar.zst"
            archive.pack(NODE, dest)
            archive.compare(NODE, dest)
            save({**config, "mode": "compressed", "archive": dest.name, "restore_mode": old})
        elif old == "compressed":
            if not NODE.exists():
                archive.restore(ARCHIVES / config["archive"], NODE)
            save({**config, "mode": mode})
            start_node()
        else:
            save({**config, "mode": mode, "ever_pruned": config.get("ever_pruned", False) or mode in ("pruned", "rolling-pruned")})
            start_node()
    except Exception:
        if settings()["mode"] in ("pruned", "full", "rolling", "rolling-pruned"):
            start_node()
        raise


def remove_uncompressed():
    config = settings()
    if config["mode"] != "compressed" or not NODE.exists():
        raise ValueError("No uncompressed copy is available.")
    stop_node()
    archive.compare(NODE, ARCHIVES / config["archive"])
    shutil.rmtree(NODE)


def run_task(action):
    global busy, message
    try:
        action()
        result = "Operation completed."
    except Exception as exc:
        result = f"Operation failed: {exc}"
    with LOCK:
        message = result
        busy = False


def schedule(action):
    global busy, worker, message
    with LOCK:
        if busy:
            return False
        busy = True
        message = "Operation in progress. This may take a long time."
        worker = threading.Thread(target=run_task, args=(action,))
        worker.start()
    return True


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/settings":
            self.respond(json.dumps(node_config.catalog(settings()["mode"])).encode(), "application/json")
            return
        if self.path == "/api/connect":
            self.respond(json.dumps(rpc_access.public_details(DATA)).encode(), "application/json")
            return
        if self.path == "/api/connect/test":
            self.respond(json.dumps(rpc_access.test_local_rpc(DATA)).encode(), "application/json")
            return
        if self.path == "/api/history":
            self.respond(json.dumps(history.read()).encode(), "application/json")
            return
        if self.path == "/api/status":
            with LOCK:
                mode = settings()["mode"]
                running = child is not None and child.poll() is None
                working = busy
            payload = metrics.snapshot(DATA, NODE, mode, running and not working)
            payload.update(mode=mode, running=running, busy=working,
                rolling=rolling_worker.snapshot() if rolling_worker else None)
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
        profile_labels = {"pruned": "Pruned", "full": "Full archival", "compressed": "Legacy cold archive", "rolling": "Full archival compressed", "rolling-pruned": "Pruned compressed"}
        storage_profile = profile_labels.get(mode, "Not configured")
        choices = ["full", "rolling", "pruned", "rolling-pruned"]
        if mode == "compressed":
            choices = [settings().get("restore_mode", "full")]
        elif settings().get("ever_pruned"):
            choices = ["pruned", "rolling-pruned"]
            if mode == "rolling":
                choices.append("rolling")
        options = ('<option value="" disabled selected>Select a profile</option>' if mode == "unconfigured" else '') + "".join(
            f'<option value="{v}"{" selected" if v == mode else ""}>{profile_labels[v]}</option>'
            for v in choices
        )
        removal = ""
        if mode == "compressed" and NODE.exists() and not working:
            removal = """<form method="post" action="/remove">
<label><input type="checkbox" name="confirm" value="yes" required>
I understand the uncompressed copy will be removed after comparison with the archive.</label>
<button>Remove uncompressed copy</button></form>"""
        template = Template((Path(__file__).parent / "dashboard.html").read_text())
        node_opts = node_config.load()
        body = template.substitute(status=status, mode=mode.title(), notice=notice,
            options=options, disabled="disabled" if working else "", removal=removal,
            storageProfile=html.escape(storage_profile),
            blockfilterindex="checked" if node_opts["blockfilterindex"] else "",
            peerblockfilters="checked" if node_opts["peerblockfilters"] else "",
            rejecttokens="checked" if node_opts["rejecttokens"] else "",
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
            if not 0 < size <= 65536:
                raise ValueError()
            raw_body = self.rfile.read(size).decode()
            if "application/json" in self.headers.get("Content-Type", ""):
                payload = json.loads(raw_body)
                form = {}
            else:
                payload = None
                form = parse_qs(raw_body)
        except (ValueError, UnicodeError):
            self.send_error(400)
            return
        if self.path == "/api/settings" and isinstance(payload, dict):
            try:
                node_config.validate(payload, settings()["mode"])
            except ValueError as exc:
                self.send_error(400, str(exc))
                return
            action = lambda: (stop_node(), node_config.save(payload, settings()["mode"]), start_node())
        elif self.path == "/api/settings/defaults":
            action = lambda: (stop_node(), node_config.restore_defaults(settings()["mode"]), start_node())
        elif self.path == "/storage":
            mode = form.get("mode", [""])[0]
            if mode not in ("pruned", "full", "compressed", "rolling", "rolling-pruned"):
                self.send_error(400)
                return
            action = lambda: change_mode(mode)
        elif self.path == "/remove" and form.get("confirm") == ["yes"]:
            action = remove_uncompressed
        elif self.path == "/node-settings":
            config = node_config.load()
            config.update({
                "blockfilterindex": form.get("blockfilterindex") == ["on"],
                "peerblockfilters": form.get("peerblockfilters") == ["on"],
                "rejecttokens": form.get("rejecttokens") == ["on"],
            })
            try:
                node_config.validate(config, settings()["mode"])
            except ValueError as exc:
                self.send_error(400, str(exc))
                return
            action = lambda: (stop_node(), node_config.save(config, settings()["mode"]), start_node())
        else:
            self.send_error(400)
            return
        if not schedule(action):
            self.send_error(409)
            return
        if self.path.startswith("/api/settings"):
            body = json.dumps({"accepted": True, "message": "Settings operation scheduled."}).encode()
            self.send_response(202)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()


def shutdown(*_):
    threading.Thread(target=server.shutdown, daemon=True).start()


def sample_history():
    while True:
        try:
            if child is not None and child.poll() is None and not busy:
                history.record(metrics.snapshot(DATA, NODE, settings()["mode"], True))
        except Exception:
            pass
        time.sleep(60)


if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    history.load()
    start_node()
    threading.Thread(target=sample_history, daemon=True).start()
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

