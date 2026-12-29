// Sort a small array and report median
#include <cstdio>
#include <cstdint>
#include <vector>
#include <algorithm>

int main() {
    std::vector<int> v = {42, 7, 19, 3, 88, 15, 27};
    std::sort(v.begin(), v.end());
    size_t n = v.size();
    double median = (n % 2 == 1)
        ? v[n/2]
        : (v[n/2 - 1] + v[n/2]) / 2.0;
    printf("%.1f\n", median);
    return 0;
}
