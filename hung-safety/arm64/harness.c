/* stdin: u32 K, u32 rows, float x[K], weights. stdout: float out[rows]. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#ifdef __aarch64__
void hs_quantize_q8(const float *, uint64_t, int8_t *, float *);
void hs_matmul_q8(const void *, const int8_t *, const float *, float *,
                  uint64_t, uint64_t, uint64_t);
#else
void matmul_set_fp16(uint64_t);
void quantize_x_q8_0(const float *, uint64_t);
void matmul_q8_0_range(const void *, const float *, float *, uint64_t,
                       uint64_t, uint64_t);
#endif
static void rd(void *p, size_t n) { if (fread(p, 1, n, stdin) != n) exit(2); }
int main(void)
{
    uint32_t k, rows;
    rd(&k, 4); rd(&rows, 4);
    if (!k || k % 32 || k > 2048 || !rows || rows > 4096) return 2;
    size_t wn = (size_t)rows * (k + k / 16);
    float *x = malloc(k * 4), *out = malloc(rows * 4);
    uint8_t *w = malloc(wn);
    if (!x || !out || !w) return 3;
    rd(x, k * 4); rd(w, wn);
#ifdef __aarch64__
    static int8_t q[2048]; static float s[64];
    hs_quantize_q8(x, k, q, s);
    hs_matmul_q8(w, q, s, out, k, 0, rows);
#else
    matmul_set_fp16(1);
    quantize_x_q8_0(x, k);
    matmul_q8_0_range(w, x, out, k, 0, rows);
#endif
    fwrite(out, 4, rows, stdout);
    free(x); free(out); free(w);
    return 0;
}
