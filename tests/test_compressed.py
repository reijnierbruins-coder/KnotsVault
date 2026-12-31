from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import server
import archive


class CompressedProfileTests(unittest.TestCase):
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

    def test_pruned_archive_restores_to_pruned(self):
        server.save({"mode": "pruned", "ever_pruned": True})
        server.NODE.mkdir()
        (server.NODE / "example").write_text("chain data")
        def pack(source, dest, **kwargs):
            dest.write_text((source / "example").read_text())
        def restore(source, dest, **kwargs):
            dest.mkdir()
            (dest / "example").write_text(source.read_text())
        with patch.object(server, "start_node") as start, patch.object(server, "stop_node"), \
             patch.object(archive, "pack", side_effect=pack), patch.object(archive, "compare") as compare, \
             patch.object(archive, "restore", side_effect=restore):
            server.change_mode("compressed")
            self.assertEqual(server.settings()["restore_mode"], "pruned")
            compare.assert_called_once()
            server.remove_uncompressed()
            self.assertFalse(server.NODE.exists())
            with self.assertRaises(ValueError):
                server.change_mode("full")
            server.change_mode("pruned")
            self.assertEqual(server.settings()["mode"], "pruned")
            self.assertEqual((server.NODE / "example").read_text(), "chain data")
            start.assert_called_once()

    def test_legacy_full_archive_restores_to_full(self):
        server.save({"mode": "compressed", "ever_pruned": False, "archive": "old.tar.zst"})
        server.NODE.mkdir()
        with patch.object(server, "start_node"), patch.object(server, "stop_node"):
            with self.assertRaises(ValueError):
                server.change_mode("pruned")
            server.change_mode("full")
        self.assertEqual(server.settings()["mode"], "full")

    def test_archive_failure_keeps_pruned_profile(self):
        server.save({"mode": "pruned", "ever_pruned": True})
        with patch.object(server, "start_node") as start, patch.object(server, "stop_node"), \
             patch.object(archive, "pack", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                server.change_mode("compressed")
            self.assertEqual(server.settings()["mode"], "pruned")
            start.assert_called_once()


if __name__ == "__main__":
    unittest.main()
