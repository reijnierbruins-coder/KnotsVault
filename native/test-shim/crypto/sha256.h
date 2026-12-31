// Test-only adapter for the Knots CSHA256 interface.
#include <cstddef>
#include <openssl/sha.h>
class CSHA256 {
    SHA256_CTX ctx;
public:
    CSHA256() { SHA256_Init(&ctx); }
    CSHA256& Write(const unsigned char* data, size_t size) { SHA256_Update(&ctx, data, size); return *this; }
    void Finalize(unsigned char* hash) { SHA256_Final(hash, &ctx); }
};
