"""Apply experimental rolling-storage hooks to the pinned source."""
import shutil

def edit(relative, replacements):
    path = root / relative
    source = path.read_text(encoding='utf-8')
    for old, new in replacements:
        if source.count(old) != 1:
            raise RuntimeError(f'{relative}: expected one occurrence of {old!r}')
        source = source.replace(old, new, 1)
    path.write_text(source, encoding='utf-8')

shutil.copyfile(here / 'kv_seal.h', root / 'src/kv_seal.h')
edit('src/flatfile.cpp', [(
    '#include <flatfile.h>', '#include <flatfile.h>\n#include <kv_seal.h>'), (
    '    // Compressed files are immutable. Never create a raw file over one.',
    '    // Sealed files are immutable, even before compression.\n'
    '    if (!read_only && kv::Sealed(path)) return nullptr;\n'
    '    // Compressed files are immutable. Never create a raw file over one.'), (
    '    FILE* file = fsbridge::fopen(path, read_only ? "rb": "rb+");',
    '''    FILE* file = fsbridge::fopen(path, read_only ? "rb": "rb+");
#if defined(__linux__) && defined(__GLIBC__)
    // The converter may have removed the raw file since the existence check.
    if (!file && read_only) file = kv::CompressedFile::Open(compressed);
#endif''')])

edit('src/node/blockstorage.cpp', [(
    '#include <flatfile.h>', '#include <flatfile.h>\n#include <kv_seal.h>'), (
    '    assert(IsPruneMode() && nManualPruneHeight > 0);',
    '    if (kv::RollingEnabled() && !kv::RollingPruned()) return;\n    assert(IsPruneMode() && nManualPruneHeight > 0);'), (
    '    LOCK2(cs_main, cs_LastBlockFile);\n    const auto target{GetPruneTargetForChainstate(chain, chainman)};',
    '    if (kv::RollingEnabled() && !kv::RollingPruned()) return;\n    LOCK2(cs_main, cs_LastBlockFile);\n    const auto target{GetPruneTargetForChainstate(chain, chainman)};'), (
    '            m_blockfile_cursors[BlockfileTypeForHeight(last_height_in_file)] = {static_cast<int>(i), 0};\n        }',
    '''            m_blockfile_cursors[BlockfileTypeForHeight(last_height_in_file)] = {static_cast<int>(i), 0};
        }
        // A previously sealed file must never become a write cursor after restart.
        for (auto& cursor : m_blockfile_cursors) {
            if (cursor && kv::Sealed(m_block_file_seq.FileName(FlatFilePos{cursor->file_num, 0}))) {
                cursor = BlockfileCursor{MaxBlockfileNum() + 1};
            }
        }
        if (kv::RollingEnabled()) {
            for (size_t i = 0; i < m_blockfile_info.size(); ++i) {
                if (!m_blockfile_info[i].nSize) continue;
                bool active = false;
                for (const auto& cursor : m_blockfile_cursors) {
                    if (cursor && cursor->file_num == static_cast<int>(i)) active = true;
                }
                if (!active) kv::Seal(m_block_file_seq.FileName(FlatFilePos{static_cast<int>(i), 0}), m_blockfile_info[i].nHeightLast);
            }
        }'''), (
    '        if (!FlushBlockFile(last_blockfile, /*fFinalize=*/true, finalize_undo)) {',
    '        const bool kv_flushed = FlushBlockFile(last_blockfile, /*fFinalize=*/true, finalize_undo);\n        if (!kv_flushed) {'), (
    '        // No undo data yet in the new file, so reset our undo-height tracking.',
    '        if (kv_flushed && kv::RollingEnabled()) {\n'
    '            kv::Seal(m_block_file_seq.FileName(FlatFilePos{last_blockfile, 0}), m_blockfile_info[last_blockfile].nHeightLast);\n'
    '        }\n        // No undo data yet in the new file, so reset our undo-height tracking.'), (
    '        const bool removed_undofile{fs::remove(m_undo_file_seq.FileName(pos), ec)};',
    '''        const bool removed_undofile{fs::remove(m_undo_file_seq.FileName(pos), ec)};
        const auto block_path = m_block_file_seq.FileName(pos);
        std::filesystem::remove(kv::Suffix(block_path, ".kvz"), ec);
        std::filesystem::remove(kv::Suffix(block_path, ".kvsealed"), ec);''')])

edit('src/init.cpp', [(
    '    const bool do_reindex_chainstate{args.GetBoolArg("-reindex-chainstate", false)};',
    '''    const bool do_reindex_chainstate{args.GetBoolArg("-reindex-chainstate", false)};
    // Reindex scans ordinary block files. Restore indexed files before starting it.
    if (do_reindex || do_reindex_chainstate) {
        for (const auto& entry : std::filesystem::directory_iterator(args.GetBlocksDirPath())) {
            if (entry.path().extension() == ".kvz" || entry.path().extension() == ".kvsealed") {
                return InitError(Untranslated("Restore KnotsVault compressed block files before reindexing."));
            }
        }
    }''')])
