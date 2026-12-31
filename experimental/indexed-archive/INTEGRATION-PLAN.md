# Native rolling compression implementation plan

## Scope and status

Target Umbrel Linux amd64 and arm64 using the pinned Knots revision in
`SOURCE.md`. This is a proposed storage backend. The experimental Python and
C++ readers are standalone. No daemon integration, automatic migration or
production release has been completed.

The goal is an online node with ordinary writes and chainstate, plus older
retained block files stored in independently compressed chunks. The existing
offline compressed profile remains separate. Compression cannot recover
blocks already pruned.

## Findings from the pinned source

* `src/flatfile.h` represents positions as a file number and byte offset.
  `FlatFileSeq::Open` returns a FILE pointer, and `src/streams.cpp` uses
  stdio reads and seeks with position-dependent on-disk obfuscation.
* `BlockManager::OpenBlockFile` and `OpenUndoFile` in
  `src/node/blockstorage.cpp` are central open paths. `ReadRawBlock` and
  `ReadBlockUndo` consume them. `src/index/txindex.cpp` also seeks through
  `OpenBlockFile`.
* Writes, allocation and flushes use `FlatFileSeq`. A file rollover can
  finalize a block file while undo writes are still pending. Finalization
  alone is insufficient to declare both immutable.
* `PruneOneBlockFile` clears block-index availability flags.
  `UnlinkPrunedFiles` removes physical block/undo files. Compression must
  preserve availability and logical offsets, while pruning must also remove
  any associated compressed representation.
* Startup and import paths check physical filenames, including
  `GetBlockPosFilename` and the import loop in `blockstorage.cpp`. File
  enumeration, reindexing and cleanup need explicit treatment.
* The pinned `src/validation.h` sets `MIN_BLOCKS_TO_KEEP` to 288.
  Existing retention locks and other index requirements also matter. A
  100-block hot window is insufficient.

## Implementation stages

### 1. Native read adapter

* Extract the experimental reader into a reusable daemon component. Reuse
  the daemon's existing hash implementation and add a pinned compression
  dependency to the project toolchain if needed. Decide whether to retain
  zlib format v1 or introduce a versioned Zstandard format after benchmarks.
* Provide bounded random access over independently compressed chunks.
  Preserve the exact original on-disk bytes and logical offsets. Let the
  existing AutoFile layer apply its position-dependent transformation.
* Evaluate a Linux stdio-compatible adapter against all AutoFile operations.
  A glibc cookie stream can support read/seek/tell/close, but has no ordinary
  file descriptor. Handle operations that require one explicitly. Keep
  ordinary files as the default. Do not silently fall back after a corrupt
  compressed read.
* Add native unit tests for boundary reads, concurrent handles, EOF,
  invalid indices, truncated chunks and checksum failures.

### 2. File lifecycle and conversion

* Track eligibility using the actual file metadata, active cursors, pending
  undo writes, prune locks and required recent window. File numbers are not
  block heights. A 1,000-block batch is a scheduling preference only.
* Convert sealed files in bounded background work. Write a new temporary
  representation, compare all logical bytes, commit the data and directory
  entries, then publish a durable manifest. Coordinate readers and writers
  with the existing block-file lifecycle locks.
* Keep the original until the manifest and compressed file are durable.
  Define recovery for interruption at every step. Never remove an active
  file. Account for temporary space and stop conversion when space is low.
* Extend pruning, startup, file discovery, import and reindex handling.
  Preserve block-index availability flags during conversion and clear them
  only when actually pruning. Account for physical compressed size as well
  as logical size. Do not change consensus rules.

### 3. Umbrel integration

* Add an opt-in experimental online-compression profile with a conservative
  hot window and bounded conversion rate. Show actual bytes saved, current
  phase, progress and errors. Keep the existing pruned/full/offline profiles.
* Provide a controlled return to ordinary files with a free-space estimate.
  Preserve a tested rollback path and document that a previous pruned node
  cannot become a full archive without recovering missing history.
* Keep the feature disabled by default until the acceptance tests pass.
  Avoid modifying or migrating an existing installation automatically.

### 4. Acceptance tests

* Build the pinned daemon with the integration on amd64 and arm64.
* Use a separate regtest node with the existing test-only fast-prune mode
  where appropriate. Generate enough blocks to span multiple files and the
  retention window. Compare historical block bytes and transaction lookups
  where supported against an ordinary node.
* Exercise undo reads and reorganizations across file boundaries, restart,
  concurrent historical reads, pruning, index retention, import/reindex,
  and restoration to ordinary files.
* Interrupt conversion before and after each durable step. Test low disk
  space, corrupted chunks and missing files using disposable data. Verify
  recovery and that incomplete conversion never discards the original.
* Measure disk savings, read latency, CPU, peak memory and node responsiveness
  on representative copied data. A successful compression round trip alone
  does not establish daemon compatibility.

## Release gate

Merge and publish an updated version only after the integrated daemon and
Umbrel tests pass. Verify the published multi-architecture images, then
update the app through Umbrel. Validate the running dashboard and node height
without modifying the user's existing data automatically. If the integrated
tests fail, leave the production app unchanged and report the failure.
