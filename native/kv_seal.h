// Experimental KnotsVault sealed block-file markers. MIT license.
#ifndef KNOTSVAULT_SEAL_H
#define KNOTSVAULT_SEAL_H
#include <cstdlib>
#if defined(__linux__)
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>
#endif
#include <stdexcept>
#include <filesystem>
#include <fstream>
#include <string>
#include <system_error>

namespace kv {
inline bool RollingEnabled() {
    const char* value = std::getenv("KNOTSVAULT_ROLLING");
    return value && std::string(value) == "1";
}
inline bool RollingPruned() {
    const char* value = std::getenv("KNOTSVAULT_ROLLING_PRUNED");
    return RollingEnabled() && value && std::string(value) == "1";
}
class PruneLock {
#if defined(__linux__)
    int fd{-1};
#endif
public:
    explicit PruneLock(const std::filesystem::path& directory) {
#if defined(__linux__)
        if (!RollingEnabled()) return;
        fd = ::open(directory.c_str(), O_RDONLY | O_DIRECTORY);
        if (fd < 0 || ::flock(fd, LOCK_EX) != 0) {
            if (fd >= 0) ::close(fd);
            throw std::runtime_error("Cannot lock block directory for pruning");
        }
#endif
    }
    ~PruneLock() {
#if defined(__linux__)
        if (fd >= 0) { ::flock(fd, LOCK_UN); ::close(fd); }
#endif
    }
    PruneLock(const PruneLock&) = delete;
    PruneLock& operator=(const PruneLock&) = delete;
};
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
