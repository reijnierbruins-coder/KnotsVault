"""Read-only node and volume statistics for the dashboard."""
from concurrent.futures import ThreadPoolExecutor
import json
import shutil
import subprocess

POOL = ThreadPoolExecutor(max_workers=4)


def rpc(node, method):
    try:
        result = subprocess.run(
            ["bitcoin-cli", f"-datadir={node}", method],
            capture_output=True, text=True, timeout=4, check=True,
        )
        data = json.loads(result.stdout)
        return data if isinstance(data, (dict, list)) else {}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def snapshot(data, node, mode, running):
    result = {"chain": None, "peers": None, "disk": None,
              "network": None, "mempool": None, "traffic": None, "peer_list": None}
    try:
        usage = shutil.disk_usage(data)
        result["disk"] = {"total": usage.total, "used": usage.used, "free": usage.free}
    except OSError:
        pass
    if not running or mode not in ("pruned", "full", "rolling"):
        return result
    methods = ("getblockchaininfo", "getnetworkinfo", "getmempoolinfo", "getnettotals", "getpeerinfo")
    futures = [POOL.submit(rpc, node, method) for method in methods]
    chain, network, mempool, traffic, peers = [future.result() for future in futures]
    if isinstance(peers, list):
        result["peer_list"] = [{key: peer.get(key) for key in ("id", "addr", "subver", "network", "inbound", "conntime", "pingtime", "synced_blocks", "bytesrecv", "bytessent")} for peer in peers if isinstance(peer, dict)]
    if chain:
        result["chain"] = {key: chain.get(key) for key in (
            "chain", "blocks", "headers", "verificationprogress",
            "initialblockdownload", "size_on_disk", "pruned", "difficulty", "mediantime")}
    result["peers"] = network.get("connections")
    if network:
        result["network"] = {key: network.get(key) for key in (
            "connections_in", "connections_out", "subversion")}
    if mempool:
        result["mempool"] = {key: mempool.get(key) for key in (
            "size", "bytes", "usage", "maxmempool")}
    if traffic:
        result["traffic"] = {key: traffic.get(key) for key in (
            "totalbytesrecv", "totalbytessent")}
    return result
