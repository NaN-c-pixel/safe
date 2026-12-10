// ARMv8.0-A (Cortex-A72) NEON port of the Q8_0 x Q8_0 path of llm.asm
// shared/matmul.asm (MIT, github.com/alesha-pro/llm.asm). No SDOT, no FP16 math.
// fp16 (v2) scales only. K: positive multiple of 32.
    .arch armv8-a
    .text

// void hs_quantize_q8(const float *x, uint64_t K, int8_t *q, float *s);
    .global hs_quantize_q8
    .type hs_quantize_q8, %function
    .balign 16
hs_quantize_q8:
    lsr     x1, x1, #5              // blocks
    mov     w4, #0x42fe0000         // 127.0f
    fmov    s16, w4
    fmov    s17, #1.0
    fdiv    s17, s17, s16           // 1/127
    movi    v18.16b, #0x81          // -127
1:  ld1     {v0.4s-v3.4s}, [x0], #64
    ld1     {v4.4s-v7.4s}, [x0], #64
    fabs    v19.4s, v0.4s
    fabs    v20.4s, v1.4s
    fmax    v19.4s, v19.4s, v20.4s
    .irp r, 2,3,4,5,6,7
    fabs    v20.4s, v\r\().4s
    fmax    v19.4s, v19.4s, v20.4s
    .endr
    fmaxv   s19, v19.4s             // max_abs
    fmul    s20, s19, s17
    str     s20, [x3], #4
    movi    v21.4s, #0              // inverse = 0 for an all-zero block
    fcmp    s19, #0.0
    b.le    2f
    fdiv    s21, s16, s19
    dup     v21.4s, v21.s[0]
2:
    .irp r, 0,1,2,3,4,5,6,7
    fmul    v\r\().4s, v\r\().4s, v21.4s
    fcvtns  v\r\().4s, v\r\().4s    // nearest-even, like vcvtps2dq
    .endr
    sqxtn   v22.4h, v0.4s
    sqxtn2  v22.8h, v1.4s
    sqxtn   v23.4h, v2.4s
    sqxtn2  v23.8h, v3.4s
    sqxtn   v24.4h, v4.4s
    sqxtn2  v24.8h, v5.4s
    sqxtn   v25.4h, v6.4s
    sqxtn2  v25.8h, v7.4s
    sqxtn   v26.8b, v22.8h
    sqxtn2  v26.16b, v23.8h
    sqxtn   v27.8b, v24.8h
    sqxtn2  v27.16b, v25.8h
    smax    v26.16b, v26.16b, v18.16b
    smax    v27.16b, v27.16b, v18.16b
    st1     {v26.16b, v27.16b}, [x2], #32
    subs    x1, x1, #1
    b.ne    1b
    ret
    .size hs_quantize_q8, .-hs_quantize_q8

// acc.4s = exact integer sum of 32 products
.macro BLK acc
    ld1     {v4.16b, v5.16b}, [x7], #32     // weights
    ld1     {v6.16b, v7.16b}, [x8], #32     // activations
    movi    \acc\().4s, #0
    smull   v16.8h, v4.8b, v6.8b
    smull2  v17.8h, v4.16b, v6.16b
    smull   v18.8h, v5.8b, v7.8b
    smull2  v19.8h, v5.16b, v7.16b
    sadalp  \acc\().4s, v16.8h
    sadalp  \acc\().4s, v17.8h
    sadalp  \acc\().4s, v18.8h
    sadalp  \acc\().4s, v19.8h
.endm

// void hs_matmul_q8(const void *W, const int8_t *xq, const float *xs,
//                   float *out, uint64_t K, uint64_t r0, uint64_t r1);
// Same float operation order as upstream ROWDOT_A5, so results are bit-exact.
    .global hs_matmul_q8
    .type hs_matmul_q8, %function
    .balign 16
hs_matmul_q8:
    cmp     x6, x5
    b.ls    9f
    add     x9, x4, x4, lsr #4      // row stride
    madd    x0, x5, x9, x0          // first row
    add     x3, x3, x5, lsl #2
    sub     x6, x6, x5              // rows left
    and     x10, x4, #~127
1:  mov     x7, x0                  // weights
    add     x11, x0, x4             // row scales
    mov     x8, x1                  // xq
    mov     x12, x2                 // xs
    movi    v20.4s, #0              // F0..F3
    fmov    s21, wzr                // tail t
    lsr     x13, x10, #7
    cbz     x13, 3f
2:  prfm    pldl1keep, [x7, #256]
    BLK     v0
    BLK     v1
    BLK     v2
    BLK     v3
    addp    v0.4s, v0.4s, v1.4s
    addp    v2.4s, v2.4s, v3.4s
    addp    v0.4s, v0.4s, v2.4s     // [T0 T1 T2 T3]
    scvtf   v0.4s, v0.4s
    ldr     d1, [x11], #8
    fcvtl   v1.4s, v1.4h
    ld1     {v2.4s}, [x12], #16
    fmul    v1.4s, v1.4s, v2.4s
    fmla    v20.4s, v0.4s, v1.4s
    subs    x13, x13, #1
    b.ne    2b
3:  sub     x13, x4, x10
    lsr     x13, x13, #5
    cbz     x13, 5f
4:  BLK     v0
    addv    s0, v0.4s
    scvtf   s0, s0
    ldr     h1, [x11], #2
    fcvt    s1, h1
    ldr     s2, [x12], #4
    fmul    s1, s1, s2
    fmadd   s21, s0, s1, s21
    subs    x13, x13, #1
    b.ne    4b
5:  faddp   v20.4s, v20.4s, v20.4s
    faddp   s20, v20.2s
    fadd    s20, s20, s21
    str     s20, [x3], #4
    add     x0, x0, x9
    subs    x6, x6, #1
    b.ne    1b
9:  ret
    .size hs_matmul_q8, .-hs_matmul_q8
    .section .note.GNU-stack,"",%progbits
