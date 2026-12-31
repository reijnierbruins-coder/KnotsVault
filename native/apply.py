"""Apply the experimental read-only adapter to the pinned Knots source tree."""
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1])
here = Path(__file__).resolve().parent
flat = root / 'src/flatfile.cpp'
source = flat.read_text(encoding='utf-8')

def replace_once(old, new):
    global source
    if source.count(old) != 1:
        raise RuntimeError(f'Pinned source mismatch: {old!r}')
    source = source.replace(old, new, 1)

replace_once('#include <flatfile.h>', '''#include <flatfile.h>
#if defined(__linux__) && defined(__GLIBC__)
#include <kv_compressed_file.h>
#endif''')
replace_once('    FILE* file = fsbridge::fopen(path, read_only ? "rb": "rb+");', '''#if defined(__linux__) && defined(__GLIBC__)
    // Compressed files are immutable. Never create a raw file over one.
    std::filesystem::path compressed{path};
    compressed += ".kvz";
    std::error_code compressed_error;
    const bool has_compressed = std::filesystem::exists(compressed, compressed_error);
    if (compressed_error) return nullptr;
    if (has_compressed && !read_only) return nullptr;
    if (has_compressed && !fs::exists(path)) {
        FILE* file = kv::CompressedFile::Open(compressed);
        if (!file) return nullptr;
        if (pos.nPos && FileSeek64(file, pos.nPos, SEEK_SET)) {
            std::fclose(file);
            return nullptr;
        }
        return file;
    }
#endif
    FILE* file = fsbridge::fopen(path, read_only ? "rb": "rb+");''')
shutil.copyfile(here / 'kv_compressed_file.h', root / 'src/kv_compressed_file.h')
flat.write_text(source, encoding='utf-8')
with (root / 'src/CMakeLists.txt').open('a', encoding='utf-8') as cmake:
    cmake.write('''
# KnotsVault experimental indexed-file reader (Linux container builds).
find_library(KV_ZLIB NAMES z libz.so.1 REQUIRED)
target_link_libraries(bitcoin_node PRIVATE ${KV_ZLIB})
''')

import runpy
runpy.run_path(str(here / 'apply_rolling.py'), init_globals={'root': root, 'here': here})
