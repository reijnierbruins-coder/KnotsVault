from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import archive


class ArchiveProgressTests(unittest.TestCase):
    def test_stream_reports_bytes(self):
        updates = []
        output = BytesIO()
        count = archive.copy_stream(BytesIO(b"abc"), output, "Compressing", 3,
                                    lambda *args: updates.append(args))
        self.assertEqual(count, 3)
        self.assertEqual(output.getvalue(), b"abc")
        self.assertEqual(updates[-1], ("Compressing", 3, 3))

    def test_tar_estimate_accounts_for_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            before = archive.tar_size(root)
            (root / "data").write_bytes(b"x" * 20000)
            self.assertGreater(archive.tar_size(root), before)

    def test_restore_reader_reports_bytes(self):
        updates = []
        reader = archive.ProgressReader(BytesIO(b"abc"), 3, lambda *args: updates.append(args))
        self.assertEqual(reader.read(2), b"ab")
        self.assertEqual(updates[-1], ("Restoring archive", 2, 3))


if __name__ == "__main__":
    unittest.main()
