"""Experimental rolling block-file conversion. The node must own the seal markers."""
import os
import fcntl
from pathlib import Path
import shutil
import threading

import indexed_archive

KEEP_BLOCKS = 288


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def convert(marker, tip, stop, progress):
    # The native prune path takes the same directory lock before unlinking.
    marker = Path(marker)
    fd = os.open(marker.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if not marker.exists():
            return 'complete'
        return _convert(marker, tip, stop, progress)
    finally:
        os.close(fd)


def _convert(marker, tip, stop, progress):
    marker = Path(marker)
    height = int(marker.read_text().strip())
    if height < 0 or height > tip - KEEP_BLOCKS:
        return 'recent'
    raw = Path(str(marker).removesuffix('.kvsealed'))
    packed = Path(str(raw) + '.kvz')
    if not raw.exists():
        if packed.exists():
            return 'complete'
        raise ValueError(f'Missing block file: {raw.name}')
    if stop.is_set():
        return 'stopped'
    before = raw.stat()
    if not packed.exists():
        # Allow for an incompressible result and leave room for normal node writes.
        if shutil.disk_usage(raw.parent).free < before.st_size * 1.05 + 256 * 1024**2:
            return 'low space'
        def report(phase, done, total):
            if stop.is_set():
                raise InterruptedError('conversion stopped')
            progress(phase, raw.name, done, total)
        indexed_archive.prepare(raw, packed, report)
    else:
        def verify(phase, done, total):
            if stop.is_set():
                raise InterruptedError('conversion stopped')
            progress(phase, raw.name, done, total)
        indexed_archive.compare(raw, packed, verify)
    after = raw.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError('sealed source changed')
    if stop.is_set():
        return 'stopped'
    if packed.stat().st_size >= raw.stat().st_size:
        packed.unlink()
        sync_directory(raw.parent)
        return 'no saving'
    # prepare() commits the verified archive before the original is removed.
    raw.unlink()
    sync_directory(raw.parent)
    return 'complete'


def restore_all(blocks):
    """Restore while the node and converter are stopped. Resume safely after interruption."""
    blocks = Path(blocks)
    for packed in sorted(blocks.glob('blk*.dat.kvz')):
        raw = Path(str(packed).removesuffix('.kvz'))
        if raw.exists():
            indexed_archive.compare(raw, packed)
        else:
            indexed_archive.restore(packed, raw)
            indexed_archive.compare(raw, packed)
        packed.unlink()
        sync_directory(blocks)
    for marker in blocks.glob('blk*.dat.kvsealed'):
        marker.unlink()
    sync_directory(blocks)


class Worker:
    def __init__(self, blocks, get_tip):
        self.blocks = Path(blocks)
        self.get_tip = get_tip
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.status = {'phase': 'Waiting for node'}
        self.thread = threading.Thread(target=self.run, daemon=True)

    def report(self, phase, name='', done=0, total=0):
        with self.lock:
            self.status = {'phase': phase, 'file': name, 'done': done, 'total': total}

    def snapshot(self):
        with self.lock:
            return dict(self.status)

    def run(self):
        skipped = set()
        while not self.stop_event.is_set():
            try:
                tip = self.get_tip()
                markers = sorted(self.blocks.glob('blk*.dat.kvsealed'))
                for marker in markers:
                    if self.stop_event.is_set():
                        break
                    if marker in skipped:
                        continue
                    result = convert(marker, tip, self.stop_event, self.report)
                    if result in ('no saving', 'complete'):
                        skipped.add(marker)
                    elif result == 'low space':
                        self.report('Waiting for free space', marker.name)
                        break
                else:
                    self.report('Waiting for sealed blocks')
            except InterruptedError:
                break
            except Exception as exc:
                self.report(f'Waiting: {exc}')
            self.stop_event.wait(30)

    def start(self):
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.thread.join()
