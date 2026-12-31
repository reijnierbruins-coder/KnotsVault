"""Experimental indexed compressed files. Offline prototype, not a node backend."""
import argparse
import hashlib
import os
from pathlib import Path
import struct
import tempfile
import threading
import zlib

MAGIC = b"KVCHNK01"
HEADER = struct.Struct("<8sIQQ")
RECORD = struct.Struct("<II32s")
OFFSET = struct.Struct("<Q")
DEFAULT_CHUNK = 1024 * 1024
MAX_CHUNK = 4 * 1024 * 1024


def pack(source, destination, chunk_size=DEFAULT_CHUNK, level=3, progress=None):
    """Create a new file. The source is never modified."""
    source, destination = Path(source), Path(destination)
    if not 4096 <= chunk_size <= MAX_CHUNK:
        raise ValueError("chunk size must be between 4 KiB and 4 MiB")
    offsets = []
    total = 0
    created = False
    try:
        with source.open("rb") as src:
            with destination.open("xb") as out:
                created = True
                out.write(HEADER.pack(MAGIC, chunk_size, 0, 0))
                total_size = os.fstat(src.fileno()).st_size
                while data := src.read(chunk_size):
                    offsets.append(out.tell())
                    compressed = zlib.compress(data, level)
                    out.write(RECORD.pack(len(data), len(compressed), hashlib.sha256(data).digest()))
                    out.write(compressed)
                    total += len(data)
                    if progress:
                        progress('Compressing', total, total_size)
                index = out.tell()
                for offset in offsets:
                    out.write(OFFSET.pack(offset))
                out.seek(0)
                out.write(HEADER.pack(MAGIC, chunk_size, total, index))
                out.flush()
                os.fsync(out.fileno())
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise
    return total


class Reader:
    """Read arbitrary logical byte ranges without expanding the whole file."""
    def __init__(self, path):
        self.lock = threading.Lock()
        self.file = Path(path).open("rb")
        try:
            size = os.fstat(self.file.fileno()).st_size
            header = self.file.read(HEADER.size)
            if len(header) != HEADER.size:
                raise ValueError("truncated header")
            magic, self.chunk_size, self.size, self.index = HEADER.unpack(header)
            if magic != MAGIC or not 4096 <= self.chunk_size <= MAX_CHUNK:
                raise ValueError("invalid format")
            count = (self.size + self.chunk_size - 1) // self.chunk_size
            if self.index < HEADER.size or self.index + count * OFFSET.size != size:
                raise ValueError("invalid index bounds")
            self.file.seek(self.index)
            self.offsets = [OFFSET.unpack(self.file.read(OFFSET.size))[0] for _ in range(count)]
            if any(not HEADER.size <= x < self.index for x in self.offsets):
                raise ValueError("invalid chunk offset")
            if self.offsets and self.offsets[0] != HEADER.size:
                raise ValueError("invalid first chunk offset")
            if any(a >= b for a, b in zip(self.offsets, self.offsets[1:])):
                raise ValueError("unordered chunk offsets")
            if not self.offsets and self.index != HEADER.size:
                raise ValueError("invalid empty file")
        except BaseException:
            self.file.close()
            raise

    def close(self):
        self.file.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _chunk(self, number):
        with self.lock:
            return self._chunk_locked(number)

    def _chunk_locked(self, number):
        start = self.offsets[number]
        end = self.offsets[number + 1] if number + 1 < len(self.offsets) else self.index
        self.file.seek(start)
        header = self.file.read(RECORD.size)
        if len(header) != RECORD.size or end - start < RECORD.size:
            raise ValueError("truncated chunk header")
        raw_size, packed_size, digest = RECORD.unpack(header)
        expected = min(self.chunk_size, self.size - number * self.chunk_size)
        if raw_size != expected or packed_size != end - start - RECORD.size:
            raise ValueError("invalid chunk size")
        # zlib's maximum overhead is small. Bound allocations for malformed files.
        if packed_size > self.chunk_size + self.chunk_size // 100 + 1024:
            raise ValueError("oversized compressed chunk")
        compressed = self.file.read(packed_size)
        if len(compressed) != packed_size:
            raise ValueError("truncated compressed chunk")
        decoder = zlib.decompressobj()
        try:
            data = decoder.decompress(compressed, raw_size + 1)
        except zlib.error as exc:
            raise ValueError("invalid compressed chunk") from exc
        if not decoder.eof or decoder.unused_data or len(data) != raw_size:
            raise ValueError("invalid decompressed size")
        if hashlib.sha256(data).digest() != digest:
            raise ValueError("chunk checksum mismatch")
        return data

    def read_at(self, offset, length):
        if offset < 0 or length < 0 or offset > self.size or length > self.size - offset:
            raise ValueError("read outside logical file")
        parts = []
        while length:
            number, within = divmod(offset, self.chunk_size)
            chunk = self._chunk(number)
            take = min(length, len(chunk) - within)
            parts.append(chunk[within:within + take])
            offset += take
            length -= take
        return b"".join(parts)


def compare(source, packed, progress=None):
    with Path(source).open("rb") as src, Reader(packed) as reader:
        if os.fstat(src.fileno()).st_size != reader.size:
            raise ValueError("size mismatch")
        offset = 0
        while data := src.read(reader.chunk_size):
            if data != reader.read_at(offset, len(data)):
                raise ValueError("content mismatch")
            offset += len(data)
            if progress:
                progress('Verifying', offset, reader.size)


def prepare(source, destination, progress=None):
    """Publish a verified archive beside a sealed file. Never remove the source."""
    source, destination = Path(source), Path(destination)
    before = source.stat()
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        candidate = Path(tmp) / 'candidate'
        pack(source, candidate, progress=progress)
        compare(source, candidate, progress=progress)
        after = source.stat()
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError('source changed during preparation')
        os.link(candidate, destination)
        if os.name == 'posix':
            directory = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)


def restore(packed, destination):
    """Restore to a new file without changing the archive or overwriting a file."""
    destination = Path(destination)
    temporary = None
    try:
        with Reader(packed) as reader:
            with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as out:
                temporary = Path(out.name)
                for offset in range(0, reader.size, reader.chunk_size):
                    out.write(reader.read_at(offset, min(reader.chunk_size, reader.size - offset)))
                out.flush()
                os.fsync(out.fileno())
        # A hard link publishes the complete file without replacing an existing path.
        os.link(temporary, destination)
        if os.name == 'posix':
            directory = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("pack", "compare", "restore"))
    parser.add_argument("source")
    parser.add_argument("packed")
    args = parser.parse_args()
    {"pack": pack, "compare": compare, "restore": restore}[args.operation](args.source, args.packed)
    print("Completed")
