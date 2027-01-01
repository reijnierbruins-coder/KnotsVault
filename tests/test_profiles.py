import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'experimental/indexed-archive/app'))
import server


class ProfileTests(unittest.TestCase):
    def test_fresh_profiles_start_without_waiting_for_sync(self):
        for mode, prune, rolling in [
            ('full', False, False), ('rolling', False, True),
            ('pruned', True, False), ('rolling-pruned', True, True),
        ]:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                with patch.multiple(server, DATA=root, NODE=root/'node',
                                    SETTINGS=root/'storage.json', child=None,
                                    rolling_worker=None), \
                     patch.object(server.rpc_access, 'ensure', return_value={'rpcauth':'test'}), \
                     patch.object(server.node_config, 'for_mode', return_value={}), \
                     patch.object(server.node_config, 'arguments', return_value=[]), \
                     patch.object(server.subprocess, 'Popen') as popen, \
                     patch.object(server.rolling, 'Worker') as worker:
                    server.change_mode(mode)
                    args, kwargs = popen.call_args
                    self.assertIn('-prune=5500' if prune else '-prune=0', args[0])
                    self.assertEqual(kwargs['env'].get('KNOTSVAULT_ROLLING') == '1', rolling)
                    self.assertEqual(kwargs['env'].get('KNOTSVAULT_ROLLING_PRUNED') == '1', mode == 'rolling-pruned')
                    self.assertEqual(worker.called, rolling)
                    self.assertEqual(server.settings()['mode'], mode)
                    self.assertEqual(server.settings()['ever_pruned'], prune)
                    server.stop_node()

    def test_pruned_history_cannot_become_full(self):
        with patch.object(server, 'settings', return_value={'mode':'rolling-pruned','ever_pruned':True}):
            for mode in ('full', 'rolling'):
                with self.assertRaises(ValueError):
                    server.change_mode(mode)


if __name__ == '__main__':
    unittest.main()
