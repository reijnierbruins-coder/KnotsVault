import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'experimental' / 'indexed-archive' / 'app'))
import rolling
import indexed_archive


class RollingTests(unittest.TestCase):
    def test_convert_restore_and_recent_guard(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(rolling, 'sync_directory'):
            blocks = Path(tmp)
            raw = blocks / 'blk00000.dat'
            raw.write_bytes(b'block data' * 20000)
            marker = Path(str(raw) + '.kvsealed')
            marker.write_text('100\n')
            stop = threading.Event()
            report = lambda *_: None
            self.assertEqual(rolling.convert(marker, 200, stop, report), 'recent')
            self.assertTrue(raw.exists())
            self.assertEqual(rolling.convert(marker, 500, stop, report), 'complete')
            self.assertFalse(raw.exists())
            self.assertEqual(rolling.convert(marker, 500, stop, report), 'complete')
            rolling.restore_all(blocks)
            self.assertEqual(raw.read_bytes(), b'block data' * 20000)
            self.assertFalse(marker.exists())

    def test_interrupted_and_corrupt_archive_preserve_raw(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(rolling, 'sync_directory'):
            raw = Path(tmp) / 'blk00000.dat'
            raw.write_bytes(b'block data' * 20000)
            marker = Path(str(raw) + '.kvsealed')
            marker.write_text('100')
            stop = threading.Event()
            stop.set()
            self.assertEqual(rolling.convert(marker, 500, stop, lambda *_: None), 'stopped')
            stop.clear()
            packed = Path(str(raw) + '.kvz')
            packed.write_bytes(b'corrupt')
            with self.assertRaises(ValueError):
                rolling.convert(marker, 500, stop, lambda *_: None)
            self.assertTrue(raw.exists())


if __name__ == '__main__':
    unittest.main()
