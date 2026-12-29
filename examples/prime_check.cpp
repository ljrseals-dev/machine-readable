// Deterministic primality test for a 64-bit integer
#include <cstdio>
#include <cstdint>
#include <cmath>

bool is_prime(uint64_t n) {
    if (n < 2) return false;
    if (n == 2 || n == 3) return true;
    if (n % 2 == 0 || n % 3 == 0) return false;
    for (uint64_t i = 5; i * i <= n; i += 6) {
        if (n % i == 0 || n % (i + 2) == 0) return false;
    }
    return true;
}

int main() {
    uint64_t n = 1000000007ULL;   // known prime
    printf("%s\n", is_prime(n) ? "prime" : "composite");
    return 0;
}
