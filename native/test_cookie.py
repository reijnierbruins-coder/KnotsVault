"""Exercise the same FILE adapter used by the experimental node build."""
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'experimental' / 'indexed-archive' / 'app'))
import indexed_archive

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    source, packed = root / 'source', root / 'source.kvz'
    data = random.Random(12).randbytes(100_000)
    source.write_bytes(data)
    indexed_archive.pack(source, packed, 4096)
    executable = os.environ['KV_COOKIE_READER']
    for offset, length in [(0, 0), (0, 100), (4090, 9000), (99_999, 1)]:
        result = subprocess.run([executable, str(packed), str(offset), str(length)], capture_output=True, check=True)
        assert result.stdout == data[offset:offset + length]
    assert subprocess.run([executable, str(packed), '100000', '1'], capture_output=True).returncode
    damaged = bytearray(packed.read_bytes())
    damaged[indexed_archive.HEADER.size + indexed_archive.RECORD.size + 10] ^= 128
    packed.write_bytes(damaged)
    assert subprocess.run([executable, str(packed), '0', '1'], capture_output=True).returncode
