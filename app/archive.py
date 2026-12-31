"""Offline cold archive utilities. The node must be stopped."""
import argparse
import os
from pathlib import Path
import stat
import subprocess
import tarfile
import tempfile


def tar_size(source):
    """Estimate the uncompressed GNU tar stream, including record padding."""
    size = 512
    for root, dirs, files in os.walk(source, followlinks=False):
        for name in dirs + files:
            info = (Path(root) / name).lstat()
            size += 512
            if stat.S_ISREG(info.st_mode):
                size += ((info.st_size + 511) // 512) * 512
    return ((size + 1024 + 10239) // 10240) * 10240


def copy_stream(source, destination, phase, total, progress):
    done = 0
    if progress:
        progress(phase, done, total)
    while True:
        chunk = source.read(1024 * 1024)
        if not chunk:
            break
        destination.write(chunk)
        done += len(chunk)
        if progress:
            progress(phase, done, total)
    return done


def pack(source, destination, progress=None):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_dir() or destination.exists() or source in destination.parents:
        raise ValueError("Use an existing source and a new archive outside it")
    if progress:
        progress("Preparing", 0, None)
    total = tar_size(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        archive = Path(temp) / "node.tar.zst"
        with archive.open("wb") as output:
            tar = subprocess.Popen(["tar", "-C", str(source), "-cf", "-", "."], stdout=subprocess.PIPE)
            try:
                zstd = subprocess.Popen(["zstd", "-T2", "-c"], stdin=subprocess.PIPE, stdout=output)
                try:
                    copy_stream(tar.stdout, zstd.stdin, "Compressing", total, progress)
                finally:
                    zstd.stdin.close()
                    code = zstd.wait()
                if code:
                    raise RuntimeError("zstd compression failed")
            finally:
                tar.stdout.close()
                code = tar.wait()
            if code:
                raise RuntimeError("tar failed")
        if progress:
            progress("Checking compressed stream", 0, None)
        subprocess.run(["zstd", "-t", str(archive)], check=True)
        archive.replace(destination)
    return total


def compare(source, archive, progress=None):
    total = tar_size(source) if progress else None
    proc = subprocess.Popen(["zstd", "-dc", str(archive)], stdout=subprocess.PIPE)
    try:
        tar = subprocess.Popen(["tar", "--compare", "-f", "-", "-C", str(source)], stdin=subprocess.PIPE)
        try:
            copy_stream(proc.stdout, tar.stdin, "Comparing archive", total, progress)
        finally:
            tar.stdin.close()
            tar_code = tar.wait()
        if tar_code:
            raise RuntimeError("Archive comparison failed")
    finally:
        proc.stdout.close()
        code = proc.wait()
    if code:
        raise RuntimeError("zstd failed")


class ProgressReader:
    def __init__(self, stream, total, progress):
        self.stream, self.total, self.progress = stream, total, progress
        self.done = 0

    def read(self, size=-1):
        data = self.stream.read(size)
        self.done += len(data)
        if self.progress:
            self.progress("Restoring archive", self.done, self.total)
        return data


def restore(archive, destination, progress=None, total=None):
    archive, destination = Path(archive).resolve(), Path(destination).resolve()
    if destination.exists():
        raise ValueError("Restore requires a new destination directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        extracted = Path(temp) / "node"
        extracted.mkdir()
        proc = subprocess.Popen(["zstd", "-dc", str(archive)], stdout=subprocess.PIPE)
        try:
            reader = ProgressReader(proc.stdout, total, progress)
            with tarfile.open(fileobj=reader, mode="r|") as tar:
                tar.extractall(extracted, filter="data")
        finally:
            proc.stdout.close()
            code = proc.wait()
        if code:
            raise RuntimeError("zstd failed")
        extracted.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["pack", "restore", "compare"])
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args()
    {"pack": pack, "restore": restore, "compare": compare}[args.operation](args.source, args.destination)
