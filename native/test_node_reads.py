"""Disposable regtest integration check. Never uses the host node data directory."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, '/prototype')
import indexed_archive


def main():
    with tempfile.TemporaryDirectory(prefix='kv-regtest-') as tmp:
        root = Path(tmp)
        args = [f'-datadir={root}', '-regtest']
        process = None

        def cli(*command):
            return subprocess.check_output(['bitcoin-cli', *args, *command], text=True, timeout=120).strip()

        def start():
            nonlocal process
            process = subprocess.Popen(['bitcoind', *args, '-fastprune', '-printtoconsole=0'])
            for _ in range(120):
                if process.poll() is not None:
                    raise RuntimeError(f'node exited with {process.returncode}')
                try:
                    cli('getblockcount')
                    return
                except subprocess.CalledProcessError:
                    time.sleep(0.5)
            raise RuntimeError('node startup timed out')

        def stop():
            nonlocal process
            if process is not None and process.poll() is None:
                cli('stop')
                process.wait(timeout=60)
            process = None

        try:
            start()
            cli('createwallet', 'test')
            address = cli('getnewaddress')
            cli('generatetoaddress', '1000', address)
            block_hash = cli('getblockhash', '1')
            original = cli('getblock', block_hash, '0')
            stop()
            blocks = root / 'regtest' / 'blocks'
            raw = blocks / 'blk00000.dat'
            if not (blocks / 'blk00001.dat').exists():
                raise RuntimeError('test did not create a sealed block file')
            compressed = blocks / 'blk00000.dat.kvz'
            indexed_archive.prepare(raw, compressed)
            backup = root / 'original-block-file'
            os.rename(raw, backup)
            start()
            if cli('getblock', block_hash, '0') != original:
                raise RuntimeError('compressed block differs from original')
            stop()
            indexed_archive.restore(compressed, raw)
            if raw.read_bytes() != backup.read_bytes():
                raise RuntimeError('restored block file differs from original')
            print('Regtest compressed read and restoration passed')
        finally:
            if process is not None and process.poll() is None:
                process.terminate()
                process.wait(timeout=60)


if __name__ == '__main__':
    main()
