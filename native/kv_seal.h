// Experimental KnotsVault sealed block-file markers. MIT license.
#ifndef KNOTSVAULT_SEAL_H
#define KNOTSVAULT_SEAL_H
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>
#include <system_error>

namespace kv {
inline bool RollingEnabled() {
    const char* value = std::getenv("KNOTSVAULT_ROLLING");
    return value && std::string(value) == "1";
}
inline std::filesystem::path Suffix(std::filesystem::path path, const char* suffix) {
    path += suffix;
    return path;
}
inline bool Sealed(const std::filesystem::path& path) {
    std::error_code ec;
    bool marker = std::filesystem::exists(Suffix(path, ".kvsealed"), ec);
    if (ec || marker) return true;
    bool compressed = std::filesystem::exists(Suffix(path, ".kvz"), ec);
    return ec || compressed;
}
inline void Seal(const std::filesystem::path& path, unsigned height) noexcept {
    try {
        std::error_code ec;
        if (!std::filesystem::exists(path, ec) || ec || Sealed(path)) return;
        auto temporary = Suffix(path, ".kvsealed.tmp");
        std::ofstream out(temporary, std::ios::trunc);
        out << height << '\n';
        out.close();
        if (!out) return;
        std::filesystem::rename(temporary, Suffix(path, ".kvsealed"), ec);
    } catch (...) { /* A missing marker only delays compression. */ }
}
}
#endif
