#include "kv_compressed_file.h"
#include <cstdlib>
#include <iostream>

int main(int argc, char** argv) {
    if (argc != 4) return 2;
    auto* f = kv::CompressedFile::Open(argv[1]);
    if (!f) return 1;
    auto offset = std::strtoull(argv[2], nullptr, 10);
    auto length = std::strtoull(argv[3], nullptr, 10);
    if (fseeko(f, offset, SEEK_SET)) { std::fclose(f); return 1; }
    for (unsigned long long i = 0; i < length; ++i) {
        int c = std::fgetc(f);
        if (c == EOF) { std::fclose(f); return 1; }
        std::cout.put(static_cast<char>(c));
    }
    return std::fclose(f) == 0 ? 0 : 1;
}
