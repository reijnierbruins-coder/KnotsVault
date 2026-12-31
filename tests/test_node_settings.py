from pathlib import Path
import tempfile
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import node_settings


class NodeSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = node_settings.PATH
        self.old_backup = node_settings.BACKUP
        node_settings.PATH = Path(self.temp.name) / "node-settings.json"
        node_settings.BACKUP = Path(self.temp.name) / "node-settings.json.bak"

    def tearDown(self):
        node_settings.PATH = self.old_path
        node_settings.BACKUP = self.old_backup
        self.temp.cleanup()

    def test_defaults_cover_all_categories(self):
        catalog = node_settings.catalog("full")
        self.assertEqual(
            {category["id"] for category in catalog["categories"]},
            {"peers", "policy", "optimization", "rpc", "network", "version", "advanced"},
        )
        self.assertTrue(catalog["restartRequired"])

    def test_invalid_saved_values_fall_back_to_defaults(self):
        node_settings.PATH.write_text('{"dbcache": "not-a-number"}')
        self.assertEqual(node_settings.load()["dbcache"], 450)

    def test_save_persists_and_creates_backup(self):
        first = node_settings.save({"dbcache": 1024, "rejecttokens": False}, "full")
        self.assertEqual(first["dbcache"], 1024)
        self.assertFalse(first["rejecttokens"])
        second = node_settings.save({"dbcache": 2048}, "full")
        self.assertEqual(second["dbcache"], 2048)
        self.assertEqual(second["rejecttokens"], False)
        self.assertTrue(node_settings.BACKUP.exists())

    def test_rejects_invalid_values_and_unknown_keys(self):
        with self.assertRaises(ValueError):
            node_settings.save({"dbcache": 2}, "full")
        with self.assertRaises(ValueError):
            node_settings.save({"not_a_knots_option": True}, "full")
        with self.assertRaises(ValueError):
            node_settings.save({"listen": 1}, "full")

    def test_filter_dependencies_and_storage_constraints(self):
        with self.assertRaises(ValueError):
            node_settings.save({"peerblockfilters": True}, "full")
        with self.assertRaises(ValueError):
            node_settings.save({"blockfilterindex": True}, "pruned")
        with self.assertRaises(ValueError):
            node_settings.save({"coinstatsindex": True}, "rolling")

    def test_pruned_profile_migrates_incompatible_indexes_off(self):
        node_settings.PATH.write_text('{"blockfilterindex": true, "peerblockfilters": true, "coinstatsindex": true}\n')
        values = node_settings.for_mode("pruned")
        self.assertFalse(values["blockfilterindex"])
        self.assertFalse(values["peerblockfilters"])
        self.assertFalse(values["coinstatsindex"])
        self.assertTrue(node_settings.BACKUP.exists())

    def test_daemon_arguments_are_generated_from_saved_settings(self):
        values = node_settings.defaults()
        values["dbcache"] = 900
        values["rejecttokens"] = False
        args = node_settings.arguments(values)
        self.assertIn("-dbcache=900", args)
        self.assertIn("-rejecttokens=0", args)
        self.assertIn("-listen=1", args)
        self.assertIn("-blockmaxsize=3985000", args)
        self.assertIn("-maxsendbuffer=5000", args)
        values["minrelaytxfee"] = 1.5
        self.assertIn("-minrelaytxfee=0.00001500", node_settings.arguments(values))


if __name__ == "__main__":
    unittest.main()
