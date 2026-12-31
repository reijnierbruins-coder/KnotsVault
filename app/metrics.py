"""Read-only node and volume statistics for the dashboard."""
import json
import shutil
import subprocess


def rpc(node, method):
    try:
        result = subprocess.run(
            ["bitcoin-cli", f"-datadir={node}", method],
            capture_output=True, text=True, timeout=4, check=True,
        )
        data = json.loads(result.stdout)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def snapshot(data, node, mode, running):
    result = {"chain": None, "peers": None, "disk": None}
    try:
        usage = shutil.disk_usage(data)
        result["disk"] = {"total": usage.total, "used": usage.used, "free": usage.free}
    except OSError:
        pass
    if not running or mode not in ("pruned", "full"):
        return result
    chain = rpc(node, "getblockchaininfo")
    network = rpc(node, "getnetworkinfo")
    if chain:
        result["chain"] = {key: chain.get(key) for key in (
            "chain", "blocks", "headers", "verificationprogress",
            "initialblockdownload", "size_on_disk", "pruned")}
    result["peers"] = network.get("connections")
    return result
