// Example thought kernel: classic two-sum (sorted array)
#include <cstdio>
#include <cstdint>
#include <vector>
#include <algorithm>

int main() {
    // Example input
    std::vector<int> nums = {2, 7, 11, 15};
    int target = 9;

    int left = 0, right = (int)nums.size() - 1;
    while (left < right) {
        int s = nums[left] + nums[right];
        if (s == target) {
            printf("%d %d\n", left, right);
            return 0;
        }
        if (s < target) ++left;
        else --right;
    }
    printf("none\n");
    return 1;
}
