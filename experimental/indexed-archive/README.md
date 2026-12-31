# Indexed compressed block files: experiment

This is an offline prototype of random-access compressed files. It does not
change KnotsVault's running node, its storage profiles, or the vendored daemon.
It cannot yet serve a block through Bitcoin Knots. Do not point it at a live
node's files for replacement or delete originals.

## Try the prototype

From this directory, create a separate archive from a copied test file:

```text
python app/indexed_archive.py pack input.dat output.kvchunk
python app/indexed_archive.py compare input.dat output.kvchunk
python -m unittest discover -s tests -v
```

The Python `Reader.read_at(offset, length)` interface reads only the needed
independently compressed chunks, including reads spanning chunk boundaries.
The format uses zlib and SHA-256 per chunk for this experiment. It creates new
outputs only. A successful comparison establishes byte equality for that file.
A standalone C++ reader in `native/indexed_read.cpp` reads the same format.
It requires C++17, zlib and OpenSSL development libraries. CI compiles it and
checks its output against Python-generated archives. This executable is not
linked into the Knots daemon.

The prototype includes tests for random and concurrent reads, empty files,
corruption, truncation, and existing destinations.

## Proposed daemon integration

The vendored Knots revision is recorded in SOURCE.md. Its
`src/flatfile.h` defines file-number and byte-offset positions.
`src/node/blockstorage.cpp` uses those positions to open block and undo
files. The pinned `src/validation.h` retains at least 288 blocks for pruning.
A 100-block hot window would therefore be too small.

1. Keep chainstate, indexes, current block/undo files and the existing minimum
   recent-block window in their native form. Treat 1,000 blocks as a possible
   batching preference, never a guarantee about file boundaries or order.
2. Select only finalized, immutable block and undo files older than the
   required window. File contents can arrive out of height order, and undo
   file boundaries need independent handling. Respect other index retention
   requirements. Do not alter pruning or consensus rules.
3. Build a chunked, indexed representation alongside each original. Preserve
   logical byte offsets and the exact stored bytes, including any existing
   on-disk encoding. Compare the entire reconstructed file before switching.
   Persist a manifest and complete the switch atomically with crash recovery.
4. Implement a native read adapter at every relevant file access path.
   Reads may span chunks. Keep writes on ordinary files. Account for file
   existence checks, imports, reindexing, pruning, undo reads and startup.
   Retire the old copy only after durable verification and explicit policy.
5. Exercise a separate regtest node against ordinary storage with identical
   blocks. Test historical reads, reorgs across segment boundaries, restart
   during conversion, low disk space, corrupted chunks, pruning, and rollback.
   Measure latency, memory, CPU and real disk savings before enabling it.

The integration needs a native backend and end-to-end daemon tests. The
prototype does not provide either. Production should remain disabled until
those tests pass on both supported architectures. The existing offline
compressed profile remains unchanged.
