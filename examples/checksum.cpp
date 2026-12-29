// Simple FNV-1a 64-bit checksum of a string
#include <cstdio>
#include <cstdint>
#include <cstring>

uint64_t fnv1a(const char* s) {
    uint64_t h = 14695981039346656037ULL;
    while (*s) {
        h ^= (uint8_t)*s++;
        h *= 1099511628211ULL;
    }
    return h;
}

int main() {
    const char* msg = "Machine Thought";
    printf("%016llx\n", (unsigned long long)fnv1a(msg));
    return 0;
}
