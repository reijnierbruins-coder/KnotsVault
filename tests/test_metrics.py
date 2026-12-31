from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import metrics


class MetricsTests(unittest.TestCase):
    def test_stopped_does_not_query_node(self):
        with patch.object(metrics, "rpc") as rpc:
            result = metrics.snapshot(Path("."), Path("node"), "compressed", False)
            rpc.assert_not_called()
            self.assertIsNone(result["chain"])
            self.assertIsNotNone(result["disk"])

    def test_running_reports_only_selected_fields(self):
        replies = {
            "getblockchaininfo": {"blocks": 42, "headers": 50, "private": "ignored"},
            "getnetworkinfo": {"connections": 8, "connections_in": 3, "connections_out": 5},
            "getmempoolinfo": {"size": 20, "bytes": 2000},
            "getpeerinfo": [],
            "getnettotals": {"totalbytesrecv": 100, "totalbytessent": 50},
        }
        with patch.object(metrics, "rpc", side_effect=lambda data, node, method: replies[method]):
            result = metrics.snapshot(Path("."), Path("node"), "full", True)
        self.assertEqual(result["chain"]["blocks"], 42)
        self.assertNotIn("private", result["chain"])
        self.assertEqual(result["peers"], 8)
        self.assertEqual(result["mempool"]["size"], 20)
        self.assertEqual(result["traffic"]["totalbytesrecv"], 100)

    def test_rolling_reports_node_statistics(self):
        replies = {
            "getblockchaininfo": {"blocks": 42, "headers": 43, "verificationprogress": 0.99,
                                 "initialblockdownload": False},
            "getnetworkinfo": {"connections": 4},
            "getmempoolinfo": {"size": 2},
            "getpeerinfo": [],
            "getnettotals": {"totalbytesrecv": 100},
        }
        with patch.object(metrics, "rpc", side_effect=lambda data, node, method: replies[method]):
            result = metrics.snapshot(Path("."), Path("node"), "rolling", True)
        self.assertEqual(result["chain"]["blocks"], 42)
        self.assertEqual(result["chain"]["headers"], 43)
        self.assertEqual(result["chain"]["verificationprogress"], 0.99)
        self.assertFalse(result["chain"]["initialblockdownload"])
        self.assertEqual(result["peers"], 4)
        self.assertEqual(result["mempool"]["size"], 2)
        self.assertEqual(result["traffic"]["totalbytesrecv"], 100)

    def test_unavailable_rpc(self):
        with patch.object(metrics.rpc_access, "cli", side_effect=subprocess.TimeoutExpired("cli", 4)):
            self.assertEqual(metrics.rpc(Path("."), Path("node"), "getblockchaininfo"), {})


if __name__ == "__main__":
    unittest.main()
