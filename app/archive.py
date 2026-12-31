"""Offline cold archive utilities. The node must be stopped."""
import argparse
from pathlib import Path
import subprocess
import tarfile
import tempfile


def pack(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_dir() or destination.exists() or source in destination.parents:
        raise ValueError("Use an existing source and a new archive outside it")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        archive = Path(temp) / "node.tar.zst"
        with archive.open("wb") as output:
            tar = subprocess.Popen(["tar", "-C", str(source), "-cf", "-", "."], stdout=subprocess.PIPE)
            try:
                subprocess.run(["zstd", "-T2", "-c"], stdin=tar.stdout, stdout=output, check=True)
            finally:
                tar.stdout.close()
                code = tar.wait()
            if code:
                raise RuntimeError("tar failed")
        subprocess.run(["zstd", "-t", str(archive)], check=True)
        archive.replace(destination)


def compare(source, archive):
    proc = subprocess.Popen(["zstd", "-dc", str(archive)], stdout=subprocess.PIPE)
    try:
        subprocess.run(["tar", "--compare", "-f", "-", "-C", str(source)],
                       stdin=proc.stdout, check=True)
    finally:
        proc.stdout.close()
        code = proc.wait()
    if code:
        raise RuntimeError("zstd failed")


def restore(archive, destination):
    archive, destination = Path(archive).resolve(), Path(destination).resolve()
    if destination.exists():
        raise ValueError("Restore requires a new destination directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        extracted = Path(temp) / "node"
        extracted.mkdir()
        proc = subprocess.Popen(["zstd", "-dc", str(archive)], stdout=subprocess.PIPE)
        try:
            with tarfile.open(fileobj=proc.stdout, mode="r|") as tar:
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
