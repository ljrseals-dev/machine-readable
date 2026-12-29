// Example thought kernel: exact sum 1..n
#include <cstdio>
#include <cstdint>

int main() {
    long long n = 1000000;
    long long sum = n * (n + 1) / 2;
    printf("%lld\n", sum);
    return 0;
}
