from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import server
import archive


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.paths = patch.multiple(server, DATA=self.root,
            SETTINGS=self.root / "storage.json", NODE=self.root / "node",
            ARCHIVES=self.root / "archives")
        self.paths.start()

    def tearDown(self):
        self.paths.stop()
        self.temp.cleanup()

    def test_initial_modes(self):
        self.assertEqual(server.settings()["mode"], "unconfigured")
        with patch.object(server, "start_node"), patch.object(server, "stop_node"):
            server.change_mode("full")
        self.assertEqual(server.settings()["mode"], "full")

    def test_pruned_cannot_become_full(self):
        with patch.object(server, "start_node"), patch.object(server, "stop_node"):
            server.change_mode("pruned")
            with self.assertRaises(ValueError):
                server.change_mode("full")

    def test_full_archive_transition(self):
        with patch.object(server, "start_node"), patch.object(server, "stop_node"), \
             patch.object(archive, "pack", return_value=10240) as pack, patch.object(archive, "compare") as compare:
            server.change_mode("full")
            server.change_mode("compressed")
            self.assertEqual(server.settings()["mode"], "compressed")
            pack.assert_called_once()
            compare.assert_called_once()

    def test_archive_requires_new_destination(self):
        with self.assertRaises(ValueError):
            archive.pack(self.root, self.root / "inside.tar.zst")
        with self.assertRaises(ValueError):
            archive.restore(self.root / "archive.tar.zst", self.root)


if __name__ == "__main__":
    unittest.main()
