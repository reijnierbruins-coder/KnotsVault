import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import server
import archive


class StorageTests(unittest.TestCase):
    def test_default_and_persisted_mode(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(server, "DATA", root), patch.object(server, "SETTINGS", root / "storage.json"):
                self.assertEqual(server.settings(), "pruned")
                server.save_mode("full")
                self.assertEqual(server.settings(), "full")
                self.assertEqual(json.loads((root / "storage.json").read_text()), {"mode": "full"})

    def test_archive_requires_new_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                archive.pack(root, root / "inside.tar.zst")
            with self.assertRaises(ValueError):
                archive.restore(root / "archive.tar.zst", root)


if __name__ == "__main__":
    unittest.main()
