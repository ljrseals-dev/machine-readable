// GCD + LCM of two integers
#include <cstdio>
#include <cstdint>
#include <numeric>   // std::gcd (C++17)

int main() {
    long long a = 123456789, b = 987654321;
    long long g = std::gcd(a, b);
    long long l = (a / g) * b;          // careful order avoids overflow when possible
    printf("gcd=%lld lcm=%lld\n", g, l);
    return 0;
}
