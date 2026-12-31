from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'experimental' / 'indexed-archive' / 'app'))
import indexed_archive


class RestoreTests(unittest.TestCase):
    def test_prepare_preserves_source_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, packed = root / 'source', root / 'packed'
            source.write_bytes(b'block data' * 10000)
            phases = []
            indexed_archive.prepare(source, packed, lambda phase, *_: phases.append(phase))
            indexed_archive.compare(source, packed)
            self.assertEqual(set(phases), {'Compressing', 'Verifying'})
            self.assertTrue(source.exists())
            original = packed.read_bytes()
            with self.assertRaises(FileExistsError):
                indexed_archive.prepare(source, packed)
            self.assertEqual(original, packed.read_bytes())

    def test_round_trip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, packed, restored = (root / name for name in ('source', 'packed', 'restored'))
            source.write_bytes(bytes(range(256)) * 1000)
            indexed_archive.pack(source, packed, 4096)
            indexed_archive.restore(packed, restored)
            self.assertEqual(source.read_bytes(), restored.read_bytes())
            restored.write_bytes(b'existing')
            with self.assertRaises(FileExistsError):
                indexed_archive.restore(packed, restored)
            self.assertEqual(restored.read_bytes(), b'existing')

    def test_corruption_does_not_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, packed, restored = (root / name for name in ('source', 'packed', 'restored'))
            source.write_bytes(b'block data' * 1000)
            indexed_archive.pack(source, packed, 4096)
            data = bytearray(packed.read_bytes())
            data[indexed_archive.HEADER.size + indexed_archive.RECORD.size + 5] ^= 128
            packed.write_bytes(data)
            with self.assertRaises(ValueError):
                indexed_archive.restore(packed, restored)
            self.assertFalse(restored.exists())


if __name__ == '__main__':
    unittest.main()
