"""Cross-language checks. Set KV_INDEXED_READER to the compiled executable."""
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import indexed_archive


@unittest.skipUnless(os.environ.get("KV_INDEXED_READER"), "native reader not built")
class NativeReaderTests(unittest.TestCase):
    def test_ranges_and_corruption(self):
        reader = os.environ["KV_INDEXED_READER"]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, packed = root / "source", root / "packed"
            data = random.Random(7).randbytes(100_000)
            source.write_bytes(data)
            indexed_archive.pack(source, packed, 4096)
            for offset, length in [(0, 0), (0, 100), (4090, 9000), (99_999, 1)]:
                result = subprocess.run([reader, str(packed), str(offset), str(length)],
                                        capture_output=True, check=True)
                self.assertEqual(result.stdout, data[offset:offset + length])
            bad_range = subprocess.run([reader, str(packed), "100000", "1"], capture_output=True)
            self.assertNotEqual(bad_range.returncode, 0)
            damaged = bytearray(packed.read_bytes())
            damaged[indexed_archive.HEADER.size + indexed_archive.RECORD.size + 10] ^= 128
            packed.write_bytes(damaged)
            bad_chunk = subprocess.run([reader, str(packed), "0", "1"], capture_output=True)
            self.assertNotEqual(bad_chunk.returncode, 0)


if __name__ == "__main__":
    unittest.main()
