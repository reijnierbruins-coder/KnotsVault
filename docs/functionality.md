# Node functionality and dashboard coverage

KnotsVault runs the vendored Bitcoin Knots daemon. The dashboard exposes a
subset of its capabilities. The daemon remains responsible for chain
validation and transaction processing.

## Available in the dashboard

* Chain height, headers, estimated verification progress and network name.
* Connected peer count and inbound/outbound totals.
* Node version, difficulty, mempool transaction count and virtual size.
* Cumulative bytes received and sent since the node started.
* Block-file size, volume free space, and storage profiles.
* Compression, archive comparison and restoration progress. Time estimates
  depend on recent throughput and are unavailable during preparation and
  compressed-stream checks.

## Local RPC and node settings

The app exposes authenticated JSON-RPC on Umbrel LAN port `18444` and P2P on LAN port `18445`. The Connect dialog shows both endpoints and can test the node's local authenticated RPC listener. A random credential pair is generated once and persisted in `data/rpc-access.json`; the Connect dialog displays the endpoint format and credentials. RPC access is restricted to private IPv4 ranges and loopback. HTTP RPC is not encrypted, so use it only on a trusted LAN and do not forward the port from your router. The settings editor exposes validated controls grouped into Peers, Policy, Optimization, RPC/REST, Network, Version, and Advanced. Values are persisted in `data/node-settings.json`; the previous version is retained as `node-settings.json.bak`. Settings are translated into daemon startup arguments and take effect after a restart. Block-filter indexing is currently restricted to full archival mode. Tor, I2P, arbitrary RPC bind settings, and chain selection are intentionally not exposed because this standalone app does not provide those services or alternate chain builds.

## Not yet exposed in the dashboard

The daemon has additional RPC categories, including block and transaction
inspection, fee estimation, wallet operations, mining information, and
node administration. These require separate interface design and testing.
Wallet balances and transaction actions are not displayed or enabled by
this dashboard. Some historical queries require data unavailable on a pruned
node. Knots-specific methods vary by version.

## References

* https://github.com/bitcoinknots/bitcoin
* https://bitcoincore.org/en/doc/29.0.0/
* https://bitcoincore.org/en/doc/29.0.0/rpc/blockchain/getmempoolinfo/
* https://bitcoincore.org/en/doc/29.0.0/rpc/network/getnettotals/
* https://bitcoincore.org/en/doc/29.0.0/rpc/network/getnetworkinfo/
