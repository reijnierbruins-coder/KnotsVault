"""Persistent credentials and authenticated local RPC connection details."""
import hashlib
import hmac
import json
import os
import secrets
import subprocess
import base64
import urllib.error
import urllib.request
from pathlib import Path

RPC_PORT = 18444
P2P_PORT = 18445
INTERNAL_RPC_PORT = 18443


def ensure(data_dir):
    path = Path(data_dir) / "rpc-access.json"
    try:
        saved = json.loads(path.read_text())
        if all(isinstance(saved.get(k), str) and saved[k] for k in ("username", "password", "salt")):
            password = saved["password"]
            username = saved["username"]
            salt = saved["salt"]
            digest = hmac.new(salt.encode(), password.encode(), hashlib.sha256).hexdigest()
            return {
                "username": username,
                "password": password,
                "rpcauth": username + ":" + salt + "$" + digest,
            }
    except (OSError, ValueError, TypeError):
        pass

    username = "knotsvault"
    password = secrets.token_urlsafe(32)
    salt = secrets.token_hex(16)
    digest = hmac.new(salt.encode(), password.encode(), hashlib.sha256).hexdigest()
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"username": username, "password": password, "salt": salt}) + "\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    return {
        "username": username,
        "password": password,
        "rpcauth": username + ":" + salt + "$" + digest,
    }



def cli(data_dir, node_dir, method, timeout=4):
    """Run bitcoin-cli using persisted credentials; send the password via stdin."""
    credentials = ensure(data_dir)
    return subprocess.run(
        [
            "bitcoin-cli",
            f"-datadir={node_dir}",
            f"-rpcport={INTERNAL_RPC_PORT}",
            f"-rpcuser={credentials['username']}",
            "-stdinrpcpass",
            method,
        ],
        input=credentials["password"] + "\n",
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )

def public_details(data_dir):
    credentials = ensure(data_dir)
    return {
        "host_hint": "<Umbrel LAN IP>",
        "port": RPC_PORT,
        "p2p_port": P2P_PORT,
        "username": credentials["username"],
        "password": credentials["password"],
        "transport": "HTTP JSON-RPC",
        "scope": "Private IPv4 networks only",
    }

def test_local_rpc(data_dir):
    """Authenticate to the node's loopback RPC endpoint and return a small status."""
    credentials = ensure(data_dir)
    token = base64.b64encode(
        (credentials["username"] + ":" + credentials["password"]).encode()
    ).decode()
    payload = json.dumps({
        "jsonrpc": "1.0",
        "id": "knotsvault-connect-test",
        "method": "getblockchaininfo",
        "params": [],
    }).encode()
    request = urllib.request.Request(
        f"http://127.0.0.1:{INTERNAL_RPC_PORT}/",
        data=payload,
        headers={
            "Authorization": "Basic " + token,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            result = json.loads(response.read().decode())
        if result.get("error"):
            return {"ok": False, "message": str(result["error"].get("message", "RPC error"))}
        chain = result.get("result") or {}
        return {
            "ok": True,
            "message": "Authenticated RPC connection succeeded.",
            "chain": chain.get("chain"),
            "blocks": chain.get("blocks"),
        }
    except urllib.error.HTTPError as exc:
        return {"ok": False, "message": "RPC authentication or request failed (HTTP %s)." % exc.code}
    except (OSError, ValueError, urllib.error.URLError):
        return {"ok": False, "message": "Node RPC is not responding. Check that the node is running."}
