// Exact Fibonacci (iterative, 64-bit)
#include <cstdio>
#include <cstdint>

int main() {
    int n = 50;                 // F(50) fits in uint64_t
    uint64_t a = 0, b = 1;
    for (int i = 0; i < n; ++i) {
        uint64_t t = a + b;
        a = b;
        b = t;
    }
    printf("%llu\n", (unsigned long long)a);
    return 0;
}
