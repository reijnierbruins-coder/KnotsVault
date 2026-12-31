// Experimental reader for the KVCHNK01 format. Not connected to Knots.
#include <algorithm>
#include <array>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <mutex>
#include <stdexcept>
#include <string>
#include <vector>
#include <openssl/sha.h>
#include <zlib.h>

class IndexedReader {
    static constexpr uint64_t HEADER = 28, RECORD = 40;
    std::ifstream file;
    std::mutex mutex;
    uint64_t size{}, index{}, chunk_size{};
    std::vector<uint64_t> offsets;

    std::vector<unsigned char> read(uint64_t at, size_t count) {
        if (at > static_cast<uint64_t>(std::numeric_limits<std::streamoff>::max()))
            throw std::runtime_error("offset too large");
        std::vector<unsigned char> bytes(count);
        file.clear();
        file.seekg(static_cast<std::streamoff>(at));
        if (!file || (count && !file.read(reinterpret_cast<char*>(bytes.data()), count)))
            throw std::runtime_error("truncated file");
        return bytes;
    }

    static uint64_t little(const unsigned char* p, unsigned n) {
        uint64_t result = 0;
        for (unsigned i = 0; i < n; ++i) result |= uint64_t(p[i]) << (8 * i);
        return result;
    }

    std::vector<unsigned char> chunk(uint64_t number) {
        const uint64_t start = offsets.at(number);
        const uint64_t end = number + 1 < offsets.size() ? offsets[number + 1] : index;
        if (end - start < RECORD) throw std::runtime_error("invalid record");
        auto header = read(start, RECORD);
        const uint64_t raw = little(header.data(), 4);
        const uint64_t packed = little(header.data() + 4, 4);
        const uint64_t expected = std::min(chunk_size, size - number * chunk_size);
        if (raw != expected || packed != end - start - RECORD ||
            packed > chunk_size + chunk_size / 100 + 1024)
            throw std::runtime_error("invalid chunk size");
        auto compressed = read(start + RECORD, packed);
        std::vector<unsigned char> data(raw);
        uLongf output_size = raw;
        uLong input_size = packed;
        if (uncompress2(data.data(), &output_size, compressed.data(), &input_size) != Z_OK ||
            output_size != raw || input_size != packed)
            throw std::runtime_error("invalid compressed chunk");
        std::array<unsigned char, SHA256_DIGEST_LENGTH> digest{};
        SHA256(data.data(), data.size(), digest.data());
        if (!std::equal(digest.begin(), digest.end(), header.begin() + 8))
            throw std::runtime_error("chunk checksum mismatch");
        return data;
    }

public:
    explicit IndexedReader(const std::filesystem::path& path) : file(path, std::ios::binary) {
        if (!file) throw std::runtime_error("cannot open archive");
        const auto length = std::filesystem::file_size(path);
        auto h = read(0, HEADER);
        if (std::string(h.begin(), h.begin() + 8) != "KVCHNK01")
            throw std::runtime_error("invalid magic");
        chunk_size = little(h.data() + 8, 4);
        size = little(h.data() + 12, 8);
        index = little(h.data() + 20, 8);
        if (chunk_size < 4096 || chunk_size > 4 * 1024 * 1024 || index < HEADER || index > length)
            throw std::runtime_error("invalid header");
        const uint64_t count = size / chunk_size + (size % chunk_size != 0);
        if ((length - index) % 8 || count != (length - index) / 8)
            throw std::runtime_error("invalid index bounds");
        for (uint64_t i = 0; i < count; ++i) {
            auto entry = read(index + i * 8, 8);
            uint64_t offset = little(entry.data(), 8);
            if (offset < HEADER || offset >= index ||
                (i == 0 ? offset != HEADER : offset <= offsets.back()))
                throw std::runtime_error("invalid chunk offset");
            offsets.push_back(offset);
        }
        if (!count && index != HEADER) throw std::runtime_error("invalid empty archive");
    }

    std::vector<unsigned char> read_at(uint64_t offset, size_t length) {
        std::lock_guard<std::mutex> guard(mutex);
        if (offset > size || length > size - offset) throw std::runtime_error("range outside file");
        std::vector<unsigned char> result;
        result.reserve(length);
        while (length) {
            auto data = chunk(offset / chunk_size);
            size_t within = offset % chunk_size;
            size_t take = std::min(length, data.size() - within);
            result.insert(result.end(), data.begin() + within, data.begin() + within + take);
            offset += take;
            length -= take;
        }
        return result;
    }
};

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw std::runtime_error("usage: indexed-read ARCHIVE OFFSET LENGTH");
        auto parse = [](const char* text) -> uint64_t {
            std::string s(text);
            if (s.empty() || s.find_first_not_of("0123456789") != std::string::npos)
                throw std::runtime_error("invalid number");
            return std::stoull(s);
        };
        auto offset = parse(argv[2]), length = parse(argv[3]);
        if (length > std::numeric_limits<size_t>::max()) throw std::runtime_error("length too large");
        IndexedReader reader(argv[1]);
        auto bytes = reader.read_at(offset, static_cast<size_t>(length));
        std::cout.write(reinterpret_cast<const char*>(bytes.data()), bytes.size());
        return std::cout ? 0 : 1;
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
