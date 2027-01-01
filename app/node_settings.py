"""Validated, persistent Bitcoin Knots settings for the standalone KnotsVault node.

Only options that this image can support without external Tor/I2P services or
additional daemons are exposed. RPC credentials, bind addresses and ports remain
managed by KnotsVault and cannot be overridden through this settings editor.
"""
import json
import os
from pathlib import Path

PATH = Path("/data/node-settings.json")
BACKUP = Path("/data/node-settings.json.bak")

CATEGORIES = [
    {"id": "peers", "label": "Peers"},
    {"id": "policy", "label": "Policy"},
    {"id": "optimization", "label": "Optimization"},
    {"id": "rpc", "label": "RPC / REST"},
    {"id": "network", "label": "Network"},
    {"id": "version", "label": "Version"},
    {"id": "advanced", "label": "Advanced"},
]

OPTIONS = {
    "maxconnections": {"category":"peers","label":"Maximum peer connections","type":"number","default":125,"min":1,"max":125,"unit":"peers","description":"Maximum number of simultaneous inbound and outbound peers."},
    "bantime": {"category":"peers","label":"Peer ban duration","type":"number","default":86400,"min":1,"max":31536000,"unit":"seconds","description":"How long a misbehaving peer remains banned."},
    "maxuploadtarget": {"category":"peers","label":"Daily upload target","type":"number","default":0,"min":0,"max":100000000,"unit":"MB / 24h","description":"Set to 0 for no upload target limit."},
    "maxreceivebuffer": {"category":"peers","label":"Maximum receive buffer","type":"number","default":5000,"min":1,"max":1000000,"unit":"KiB","description":"Maximum memory buffer for incoming peer data."},
    "maxsendbuffer": {"category":"peers","label":"Maximum send buffer","type":"number","default":5000,"min":1,"max":1000000,"unit":"KiB","description":"Maximum memory buffer for outgoing peer data."},
    "peertimeout": {"category":"peers","label":"Peer response timeout","type":"number","default":60,"min":1,"max":3600,"unit":"seconds","description":"Disconnect peers that do not respond within this time."},
    "timeout": {"category":"peers","label":"Connection handshake timeout","type":"number","default":5000,"min":1,"max":120000,"unit":"milliseconds","description":"Maximum time allowed for a new peer connection handshake."},
    "peerblockfilters": {"category":"peers","label":"Serve compact block filters","type":"boolean","default":False,"description":"Serve compact block filters to compatible light clients. Requires the block filter index."},
    "blockfilterindex": {"category":"peers","label":"Build block filter index","type":"boolean","default":False,"description":"Build and retain the basic compact block filter index. Requires full archival mode in this KnotsVault release."},
    "peerbloomfilters": {"category":"peers","label":"Serve legacy Bloom filters","type":"boolean","default":False,"description":"Enable the legacy BIP37 Bloom filter protocol."},
    "datacarrier": {"category":"policy","label":"Allow data-carrier transactions","type":"boolean","default":True,"description":"Allow standard transactions carrying data in outputs."},
    "datacarriersize": {"category":"policy","label":"Maximum data-carrier size","type":"number","default":83,"min":0,"max":1000000,"unit":"bytes","description":"Maximum permitted data-carrier payload size."},
    "permitbaremultisig": {"category":"policy","label":"Permit bare multisig","type":"boolean","default":False,"description":"Treat bare multisig outputs as standard."},
    "permitbarepubkey": {"category":"policy","label":"Permit bare public-key outputs","type":"boolean","default":False,"description":"Treat bare public-key outputs as standard."},
    "rejecttokens": {"category":"policy","label":"Reject token transactions","type":"boolean","default":True,"description":"Enable the BLAKE2b Knots token-rejection policy."},
    "rejectparasites": {"category":"policy","label":"Reject parasite transactions","type":"boolean","default":True,"description":"Enable the Knots parasite-transaction rejection policy."},
    "acceptnonstddatacarrier": {"category":"policy","label":"Accept non-standard data carriers","type":"boolean","default":False,"description":"Allow non-standard data-carrier transactions into the mempool."},
    "permitbaredatacarrier": {"category":"policy","label":"Permit bare data-carrier transactions","type":"boolean","default":False,"description":"Relay transactions that only contain data-carrier outputs."},
    "maxscriptsize": {"category":"policy","label":"Maximum script size","type":"number","default":1650,"min":1,"max":1000000,"unit":"bytes","description":"Maximum size of scripts, including witness data, relayed and mined by the node."},
    "datacarriercost": {"category":"policy","label":"Data-carrier cost","type":"number","default":1,"min":0,"max":1000000,"unit":"vbytes per byte","description":"Minimum virtual-byte cost assigned to each byte of arbitrary data."},
    "blockmintxfee": {"category":"policy","label":"Minimum block-template transaction fee","type":"number","default":1.0,"min":0,"max":2100000000000,"step":0.001,"unit":"sat/vB","description":"Minimum fee rate considered when constructing block templates."},
    "minrelaytxfee": {"category":"policy","label":"Minimum transaction relay fee","type":"number","default":1.0,"min":0,"max":2100000000000,"step":0.001,"unit":"sat/vB","description":"Minimum fee rate for transaction relay and mempool admission."},
    "incrementalrelayfee": {"category":"policy","label":"Replacement fee increment","type":"number","default":1.0,"min":0,"max":2100000000000,"step":0.001,"unit":"sat/vB","description":"Minimum fee-rate increase required to replace a transaction."},
    "blockmaxsize": {"category":"policy","label":"Maximum block size","type":"number","default":3985000,"min":1000,"max":4000000,"unit":"bytes","description":"Maximum block size used when constructing block templates."},
    "blockmaxweight": {"category":"policy","label":"Maximum block weight","type":"number","default":3985000,"min":4000,"max":4000000,"unit":"weight units","description":"Maximum BIP141 block weight used when constructing block templates."},
    "dbcache": {"category":"optimization","label":"Database cache","type":"number","default":450,"min":4,"max":16384,"unit":"MiB","description":"Memory allocated to the chain database cache. Higher values can speed initial synchronization but use more RAM."},
    "maxmempool": {"category":"optimization","label":"Maximum mempool size","type":"number","default":300,"min":5,"max":100000,"unit":"MiB","description":"Maximum memory used by the transaction mempool."},
    "mempoolexpiry": {"category":"optimization","label":"Mempool expiry","type":"number","default":336,"min":1,"max":65535,"unit":"hours","description":"Time after which transactions are expired from the mempool."},
    "persistmempool": {"category":"optimization","label":"Persist mempool","type":"boolean","default":True,"description":"Save and reload the mempool across node restarts."},
    "maxorphantx": {"category":"optimization","label":"Maximum orphan transactions","type":"number","default":100,"min":0,"max":100000,"unit":"transactions","description":"Maximum number of orphan transactions retained."},
    "blockreconstructionextratxn": {"category":"optimization","label":"Extra block reconstruction transactions","type":"number","default":32768,"min":0,"max":100000,"unit":"transactions","description":"Additional transactions kept to improve compact block reconstruction."},
    "blockreconstructionextratxnsize": {"category":"optimization","label":"Block reconstruction memory limit","type":"number","default":10,"min":0,"max":100000,"unit":"MiB","description":"Memory limit for extra transactions retained for compact block reconstruction."},
    "coinstatsindex": {"category":"optimization","label":"Coin statistics index","type":"boolean","default":False,"description":"Build an additional index to speed up gettxoutsetinfo. Uses extra disk space and is restricted to full archival mode."},
    "rest": {"category":"rpc","label":"Enable REST interface","type":"boolean","default":False,"description":"Expose the Bitcoin REST API on the node's RPC listener."},
    "rpcworkqueue": {"category":"rpc","label":"RPC work queue","type":"number","default":128,"min":1,"max":10000,"unit":"requests","description":"Maximum queued RPC work items."},
    "listen": {"category":"network","label":"Accept incoming P2P connections","type":"boolean","default":True,"description":"Allow other Bitcoin nodes to connect to this node on the published P2P port."},
    "blocksonly": {"category":"advanced","label":"Blocks-only mode","type":"boolean","default":False,"description":"Do not relay or accept unconfirmed transactions from peers."},
    "checkblocks": {"category":"advanced","label":"Startup block verification depth","type":"number","default":6,"min":0,"max":1000000,"unit":"blocks","description":"Number of recent blocks checked at startup. 0 checks all blocks."},
    "checklevel": {"category":"advanced","label":"Startup verification level","type":"number","default":3,"min":0,"max":4,"unit":"level","description":"Depth of consistency checks performed during startup verification."},
}

def defaults():
    return {key: meta["default"] for key, meta in OPTIONS.items()}

def load():
    values = defaults()
    try:
        stored = json.loads(PATH.read_text())
        if isinstance(stored, dict):
            for key in OPTIONS:
                if key in stored:
                    values[key] = stored[key]
    except (OSError, ValueError, TypeError):
        pass
    # Migrate the three early KnotsVault controls without losing their values.
    try:
        return validate(values, "full", apply_defaults=True)
    except ValueError:
        # A manually edited or obsolete settings file must not prevent the node
        # from starting; defaults are used until the user saves a valid profile.
        return defaults()

def validate(candidate, mode, apply_defaults=False):
    if not isinstance(candidate, dict):
        raise ValueError("Settings must be an object.")
    values = defaults() if apply_defaults else load()
    for key, value in candidate.items():
        if key not in OPTIONS:
            raise ValueError(f"Unknown setting: {key}")
        meta = OPTIONS[key]
        if meta["type"] == "boolean":
            if not isinstance(value, bool):
                raise ValueError(f"{key} must be true or false.")
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be a number.")
            if float(meta.get("step", 1)).is_integer() and not float(value).is_integer():
                raise ValueError(f"{key} must be a whole number.")
            if value < meta["min"] or value > meta["max"]:
                raise ValueError(f"{key} must be between {meta['min']} and {meta['max']}.")
        values[key] = value
    if values["peerblockfilters"] and not values["blockfilterindex"]:
        raise ValueError("Serving compact block filters requires the block filter index.")
    if mode in ("pruned", "rolling", "rolling-pruned") and values["coinstatsindex"]:
        raise ValueError("The coin statistics index requires full archival mode in this KnotsVault release.")
    if mode in ("pruned", "rolling", "rolling-pruned") and values["blockfilterindex"]:
        raise ValueError("Block filter indexing is disabled for pruned and online-compressed profiles in this release.")
    return values

def save(candidate, mode):
    values = validate(candidate, mode)
    PATH.parent.mkdir(parents=True, exist_ok=True)
    if PATH.exists():
        tmp_backup = BACKUP.with_suffix(".tmp")
        tmp_backup.write_bytes(PATH.read_bytes())
        os.replace(tmp_backup, BACKUP)
    tmp = PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(values, indent=2, sort_keys=True) + "\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, PATH)
    return values

def restore_defaults(mode):
    return save(defaults(), mode)

def for_mode(mode):
    """Disable indexes that cannot run with a pruned storage profile."""
    values = load()
    changed = False
    if mode in ("pruned", "rolling", "rolling-pruned"):
        for key in ("blockfilterindex", "peerblockfilters", "coinstatsindex"):
            if values[key]:
                values[key] = False
                changed = True
    if changed:
        save(values, mode)
    return values

def arguments(values):
    args = []
    for key, meta in OPTIONS.items():
        value = values[key]
        if meta["type"] == "boolean":
            args.append(f"-{key}={1 if value else 0}")
        elif key in ("blockmintxfee", "minrelaytxfee", "incrementalrelayfee"):
            args.append(f"-{key}={float(value) / 100000:.8f}")
        else:
            args.append(f"-{key}={value}")
    return args

def catalog(mode):
    values = load()
    result = []
    for category in CATEGORIES:
        fields = []
        if category["id"] == "version":
            fields.append({"key":"version","label":"Bitcoin Knots build","type":"readonly","value":"Vendored BLAKE2b build","description":"KnotsVault ships its own pinned BLAKE2b build; version changes are delivered with KnotsVault releases."})
        else:
            for key, meta in OPTIONS.items():
                if meta["category"] == category["id"]:
                    fields.append({"key":key, **meta, "value":values[key]})
        if fields:
            result.append({"id":category["id"],"label":category["label"],"fields":fields})
    return {"categories":result,"mode":mode,"restartRequired":True}
