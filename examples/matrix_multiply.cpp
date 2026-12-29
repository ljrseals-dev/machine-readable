// Small dense matrix multiply (row-major)
#include <cstdio>
#include <cstdint>
#include <vector>

int main() {
    // 2x2 * 2x2 demo
    double A[2][2] = {{1.0, 2.0}, {3.0, 4.0}};
    double B[2][2] = {{5.0, 6.0}, {7.0, 8.0}};
    double C[2][2] = {{0}};

    for (int i = 0; i < 2; ++i)
        for (int j = 0; j < 2; ++j)
            for (int k = 0; k < 2; ++k)
                C[i][j] += A[i][k] * B[k][j];

    printf("%.1f %.1f\n%.1f %.1f\n",
           C[0][0], C[0][1], C[1][0], C[1][1]);
    return 0;
}
