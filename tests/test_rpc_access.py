from pathlib import Path
import json
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import rpc_access


class RpcAccessTests(unittest.TestCase):
    def test_credentials_are_persistent_and_auth_hash_is_correct(self):
        with tempfile.TemporaryDirectory() as temp:
            first = rpc_access.ensure(temp)
            second = rpc_access.ensure(temp)
            self.assertEqual(first, second)
            username, salt, digest = first["rpcauth"].split(":")[0], first["rpcauth"].split(":")[1].split("$")[0], first["rpcauth"].split("$")[1]
            import hashlib, hmac
            expected = hmac.new(salt.encode(), first["password"].encode(), hashlib.sha256).hexdigest()
            self.assertEqual(username, first["username"])
            self.assertEqual(digest, expected)
            self.assertEqual((Path(temp) / "rpc-access.json").stat().st_mode & 0o777, 0o600)

    def test_public_details_only_returns_connection_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            details = rpc_access.public_details(temp)
            self.assertEqual(details["port"], 18444)
            self.assertEqual(details["p2p_port"], 18445)
            self.assertEqual(details["username"], "knotsvault")
            self.assertTrue(details["password"])
            self.assertEqual(details["scope"], "Private IPv4 networks only")


if __name__ == "__main__":
    unittest.main()
