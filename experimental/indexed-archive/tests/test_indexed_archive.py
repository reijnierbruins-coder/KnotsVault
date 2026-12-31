from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import random
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import indexed_archive as archive


class IndexedArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.packed = self.root / "packed"
        self.data = random.Random(42).randbytes(180_123) + b"repeat" * 8000
        self.source.write_bytes(self.data)

    def tearDown(self):
        self.temp.cleanup()

    def test_roundtrip_and_random_ranges(self):
        self.assertEqual(archive.pack(self.source, self.packed, 4096), len(self.data))
        archive.compare(self.source, self.packed)
        rng = random.Random(5)
        with archive.Reader(self.packed) as reader:
            ranges = [(0, 0), (4090, 40), (len(self.data), 0)]
            ranges += [(n, rng.randrange(min(9000, len(self.data) - n) + 1))
                       for n in (rng.randrange(len(self.data)) for _ in range(100))]
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda r: reader.read_at(*r), ranges))
            for (offset, length), result in zip(ranges, results):
                self.assertEqual(result, self.data[offset:offset + length])
            for offset, length in [(-1, 1), (0, -1), (len(self.data), 1)]:
                with self.assertRaises(ValueError):
                    reader.read_at(offset, length)

    def test_empty(self):
        self.source.write_bytes(b"")
        archive.pack(self.source, self.packed)
        archive.compare(self.source, self.packed)
        with archive.Reader(self.packed) as reader:
            self.assertEqual(reader.read_at(0, 0), b"")

    def test_corruption_and_truncation(self):
        archive.pack(self.source, self.packed, 4096)
        original = self.packed.read_bytes()
        damaged = bytearray(original)
        damaged[archive.HEADER.size + archive.RECORD.size + 10] ^= 0x80
        self.packed.write_bytes(damaged)
        with archive.Reader(self.packed) as reader:
            with self.assertRaises(ValueError):
                reader.read_at(0, 1)
        self.packed.write_bytes(original[:-1])
        with self.assertRaises(ValueError):
            archive.Reader(self.packed)

    def test_existing_destination_is_unchanged(self):
        self.packed.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            archive.pack(self.source, self.packed)
        self.assertEqual(self.packed.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
