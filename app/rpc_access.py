"""Persistent credentials and authenticated local RPC connection details."""
import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path

RPC_PORT = 18444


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


def public_details(data_dir):
    credentials = ensure(data_dir)
    return {
        "host_hint": "<Umbrel LAN IP>",
        "port": RPC_PORT,
        "username": credentials["username"],
        "password": credentials["password"],
        "transport": "HTTP JSON-RPC",
        "scope": "Private IPv4 networks only",
    }
