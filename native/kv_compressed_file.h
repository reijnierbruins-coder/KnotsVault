// KnotsVault experimental read-only indexed block-file adapter.
// Distributed under the MIT license. Linux/glibc only.
#ifndef KNOTSVAULT_COMPRESSED_FILE_H
#define KNOTSVAULT_COMPRESSED_FILE_H

#include <crypto/sha256.h>
#include <algorithm>
#include <array>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <limits>
#include <memory>
#include <stdexcept>
#include <vector>

extern "C" int uncompress2(unsigned char*, unsigned long*, const unsigned char*, unsigned long*);

namespace kv {
class CompressedFile {
    std::FILE* m_file{};
    uint64_t m_size{}, m_index{}, m_chunk_size{}, m_position{};
    std::vector<uint64_t> m_offsets;
    uint64_t m_cached_number{std::numeric_limits<uint64_t>::max()};
    std::vector<unsigned char> m_cached;

    static uint64_t Little(const unsigned char* p, unsigned n) {
        uint64_t v = 0;
        for (unsigned i = 0; i < n; ++i) v |= uint64_t(p[i]) << (8 * i);
        return v;
    }
    std::vector<unsigned char> Read(uint64_t at, size_t count) {
        if (at > uint64_t(std::numeric_limits<off_t>::max()) ||
            fseeko(m_file, static_cast<off_t>(at), SEEK_SET)) throw std::runtime_error("seek");
        std::vector<unsigned char> bytes(count);
        if (count && std::fread(bytes.data(), 1, count, m_file) != count) throw std::runtime_error("read");
        return bytes;
    }
    void Load(uint64_t number) {
        if (number == m_cached_number) return;
        const auto start = m_offsets.at(number);
        const auto end = number + 1 < m_offsets.size() ? m_offsets[number + 1] : m_index;
        if (end < start || end - start < 40) throw std::runtime_error("record");
        auto h = Read(start, 40);
        auto raw = Little(h.data(), 4), packed = Little(h.data() + 4, 4);
        if (raw != std::min(m_chunk_size, m_size - number * m_chunk_size) ||
            packed != end - start - 40 || packed > m_chunk_size + m_chunk_size / 100 + 1024)
            throw std::runtime_error("record size");
        auto input = Read(start + 40, packed);
        std::vector<unsigned char> output(raw);
        unsigned long out_size = raw, in_size = packed;
        if (uncompress2(output.data(), &out_size, input.data(), &in_size) != 0 ||
            out_size != raw || in_size != packed) throw std::runtime_error("inflate");
        std::array<unsigned char, 32> hash{};
        CSHA256().Write(output.data(), output.size()).Finalize(hash.data());
        if (!std::equal(hash.begin(), hash.end(), h.begin() + 8)) throw std::runtime_error("checksum");
        m_cached = std::move(output);
        m_cached_number = number;
    }
public:
    explicit CompressedFile(const std::filesystem::path& path) {
        m_file = std::fopen(path.c_str(), "rb");
        if (!m_file) throw std::runtime_error("open");
        try {
            if (fseeko(m_file, 0, SEEK_END)) throw std::runtime_error("size");
            const auto length = ftello(m_file);
            auto h = Read(0, 28);
            if (std::memcmp(h.data(), "KVCHNK01", 8)) throw std::runtime_error("magic");
            m_chunk_size = Little(h.data() + 8, 4);
            m_size = Little(h.data() + 12, 8);
            m_index = Little(h.data() + 20, 8);
            if (length < 0 || m_chunk_size < 4096 || m_chunk_size > 4194304 ||
                m_index < 28 || m_index > uint64_t(length) ||
                (uint64_t(length) - m_index) % 8) throw std::runtime_error("header");
            auto count = m_size / m_chunk_size + (m_size % m_chunk_size != 0);
            if (count != (uint64_t(length) - m_index) / 8 || (!count && m_index != 28))
                throw std::runtime_error("index bounds");
            for (uint64_t i = 0; i < count; ++i) {
                auto entry = Read(m_index + i * 8, 8);
                auto offset = Little(entry.data(), 8);
                if (offset < 28 || offset >= m_index ||
                    (i ? offset <= m_offsets.back() : offset != 28)) throw std::runtime_error("index order");
                m_offsets.push_back(offset);
            }
        } catch (...) { std::fclose(m_file); m_file = nullptr; throw; }
    }
    ~CompressedFile() { if (m_file) std::fclose(m_file); }
    static ssize_t CookieRead(void* cookie, char* dest, size_t count) noexcept {
        auto& self = *static_cast<CompressedFile*>(cookie);
        try {
            count = std::min<uint64_t>(count, self.m_size - self.m_position);
            size_t done = 0;
            while (done < count) {
                self.Load(self.m_position / self.m_chunk_size);
                size_t within = self.m_position % self.m_chunk_size;
                size_t take = std::min(count - done, self.m_cached.size() - within);
                std::memcpy(dest + done, self.m_cached.data() + within, take);
                done += take; self.m_position += take;
            }
            return done;
        } catch (...) { errno = EIO; return -1; }
    }
    static int CookieSeek(void* cookie, off64_t* offset, int whence) noexcept {
        auto& self = *static_cast<CompressedFile*>(cookie);
        uint64_t base = whence == SEEK_SET ? 0 : whence == SEEK_CUR ? self.m_position : self.m_size;
        if ((whence != SEEK_SET && whence != SEEK_CUR && whence != SEEK_END) ||
            base > uint64_t(INT64_MAX) || (*offset < 0 && uint64_t(-(*offset + 1)) + 1 > base) ||
            (*offset >= 0 && uint64_t(*offset) > uint64_t(INT64_MAX) - base)) { errno = EINVAL; return -1; }
        uint64_t position = *offset < 0 ? base - (uint64_t(-(*offset + 1)) + 1) : base + uint64_t(*offset);
        if (position > self.m_size) { errno = EINVAL; return -1; }
        self.m_position = position; *offset = position; return 0;
    }
    static int CookieClose(void* cookie) noexcept { delete static_cast<CompressedFile*>(cookie); return 0; }
    static std::FILE* Open(const std::filesystem::path& path) noexcept {
        try {
            auto object = std::make_unique<CompressedFile>(path);
            cookie_io_functions_t ops{};
            ops.read = CookieRead; ops.seek = CookieSeek; ops.close = CookieClose;
            auto* file = fopencookie(object.get(), "rb", ops);
            if (file) object.release();
            return file;
        } catch (...) { errno = EIO; return nullptr; }
    }
};
}
#endif
